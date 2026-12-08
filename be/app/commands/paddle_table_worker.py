"""Experimental CPU table pipeline; explicit local weights, no application DB."""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pipeline_config(manifest):
    roles={"layout":"PicoDet_layout_1x_table","structure":"SLANet_plus",
        "detector":"PP-OCRv3_mobile_det","recognizer":"latin_PP-OCRv3_mobile_rec"}
    if not isinstance(manifest,dict) or manifest.get("version")!="scanofy.paddle-table-models.v1":
        raise ValueError("Unsupported local model manifest.")
    models=manifest.get("models")
    if not isinstance(models,dict) or set(models)!=set(roles):
        raise ValueError("All four local model roles must be explicit.")
    for role,name in roles.items():
        model=models[role]
        if not isinstance(model,dict) or model.get("model_name")!=name or not isinstance(model.get("model_dir"),str) or not model["model_dir"]:
            raise ValueError("Wrong or missing model identity/path.")
        folder=Path(model["model_dir"])
        files=model.get("files")
        if not isinstance(files,dict) or set(files)!={"inference.json","inference.pdiparams","inference.yml"}:
            raise ValueError("Model manifest must bind all inference files.")
        for filename,expected in files.items():
            path=folder/filename
            if not path.is_file() or digest(path)!=expected:
                raise ValueError("Local model file missing or hash changed; no automatic download.")
    def module(role,module_name):
        return {"module_name":module_name,"model_name":roles[role],"model_dir":models[role]["model_dir"]}
    detector={**module("detector","text_detection"),"limit_side_len":960,"limit_type":"max",
        "max_side_limit":4000,"thresh":0.3,"box_thresh":0.6,"unclip_ratio":1.5}
    recognizer={**module("recognizer","text_recognition"),"batch_size":1,"score_thresh":0.0}
    return {"pipeline_name":"table_recognition","use_doc_preprocessor":False,"use_layout_detection":True,"use_ocr_model":True,
        "SubModules":{"LayoutDetection":module("layout","layout_detection"),
            "TableStructureRecognition":module("structure","table_structure_recognition")},
        "SubPipelines":{"GeneralOCR":{"pipeline_name":"OCR","text_type":"general", "use_doc_preprocessor":False,
            "use_textline_orientation":False,"SubModules":{"TextDetection":detector,"TextRecognition":recognizer}}}}


def run(source,output,models_path,dpi=144):
    manifest=json.loads(models_path.read_text(encoding="utf-8"))
    config=pipeline_config(manifest)  # Validate every weight before importing/initializing PaddleX.
    output.mkdir(parents=True,exist_ok=False)
    from app.core.config import get_settings
    from app.services.cpu_slots import cpu_slot
    from app.commands.paddle_worker import raster_pages
    settings=get_settings()
    with cpu_slot(settings._resolve_workspace_path(settings.worker_lock_dir),settings.cpu_max_concurrent_jobs):
        # ModelScope imports Torch through PaddleX; load its Windows DLLs before Paddle.
        import torch  # noqa: F401
        import paddle
        from paddlex import create_pipeline
        from paddlex.inference.utils.pp_option import PaddlePredictorOption
        if paddle.device.is_compiled_with_cuda():
            raise ValueError("This experimental variant requires installed CPU PaddlePaddle.")
        option=PaddlePredictorOption(device_type="cpu",run_mode="paddle",cpu_threads=4)
        pipeline=create_pipeline(config=config,device="cpu",pp_option=option,use_hpip=False)
        pages=[]
        for number,image,(width,height),transform in raster_pages(source,output,dpi,50,25_000_000):
            results=list(pipeline.predict(str(image),use_doc_orientation_classify=False,use_doc_unwarping=False,
                use_layout_detection=True,use_ocr_model=True,use_ocr_results_with_table_cells=True))
            if len(results)!=1:
                raise ValueError("Expected one table-pipeline result per page.")
            result=results[0].json["res"]
            if not isinstance(result,dict) or not isinstance(result.get("table_res_list"),list):
                raise ValueError("Table pipeline returned no table result list.")
            (output/f"page-{number:04d}.json").write_bytes(json.dumps(result,ensure_ascii=False,allow_nan=False).encode())
            pages.append({"page_number":number,"width":width,"height":height,"transform":transform,"result":result})
        raw={"schema":"scanofy.paddle-table.v1","engine":"paddleocr","variant":"paddleocr_table_v1",
            "source_sha256":digest(source),"metadata":{"device":"cpu","threads":4,"run_mode":"paddle",
                "render_dpi":dpi,"models_manifest_sha256":digest(models_path),
                "packages":{name:version(name) for name in ("paddleocr","paddlex","paddlepaddle")},
                "pipeline_config":config},"pages":pages}
        (output/"raw_output.json").write_bytes(json.dumps(raw,ensure_ascii=False,allow_nan=False,indent=2).encode())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--models",type=Path,required=True)
    parser.add_argument("--dpi",type=int,default=144)
    args=parser.parse_args()
    if not 72<=args.dpi<=300:
        raise ValueError("Invalid render DPI.")
    run(args.input,args.output,args.models,args.dpi)


if __name__=="__main__":
    main()

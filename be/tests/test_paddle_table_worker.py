import hashlib

import pytest

from app.commands.paddle_table_worker import pipeline_config


def manifest(tmp_path):
    names={"layout":"PicoDet_layout_1x_table","structure":"SLANet_plus",
        "detector":"PP-OCRv3_mobile_det","recognizer":"latin_PP-OCRv3_mobile_rec"}
    result={"version":"scanofy.paddle-table-models.v1","models":{}}
    for role,name in names.items():
        folder=tmp_path/role
        folder.mkdir()
        files={}
        for filename in ("inference.json","inference.pdiparams","inference.yml"):
            path=folder/filename
            path.write_bytes((role+filename).encode())
            files[filename]=hashlib.sha256(path.read_bytes()).hexdigest()
        result["models"][role]={"model_name":name,"model_dir":str(folder),"files":files}
    return result


def test_only_explicit_local_models_enabled_and_no_orientation_or_unwarping(tmp_path):
    data=manifest(tmp_path)
    config=pipeline_config(data)
    assert config["use_layout_detection"] and not config["use_doc_preprocessor"]
    assert set(config["SubModules"])=={"LayoutDetection","TableStructureRecognition"}
    assert not config["SubPipelines"]["GeneralOCR"]["use_textline_orientation"]
    assert config["SubModules"]["LayoutDetection"]["model_dir"]==data["models"]["layout"]["model_dir"]


@pytest.mark.parametrize("change",["missing_role","wrong_name","empty_path","bad_hash","missing_file","extra_file"])
def test_preflight_fails_before_model_initialization(tmp_path,change):
    data=manifest(tmp_path)
    model=data["models"]["structure"]
    if change=="missing_role":
        del data["models"]["recognizer"]
    elif change=="wrong_name":
        model["model_name"]="other"
    elif change=="empty_path":
        model["model_dir"]=""
    elif change=="bad_hash":
        model["files"]["inference.json"]="bad"
    elif change=="missing_file":
        from pathlib import Path
        (Path(model["model_dir"])/"inference.pdiparams").unlink()
    else:
        model["files"]["../escape"]="bad"
    with pytest.raises(ValueError):
        pipeline_config(data)

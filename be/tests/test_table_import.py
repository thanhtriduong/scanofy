from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from ai.evaluation.table_import import html_grid, mineru_table, UnsupportedTable


def grid(html):
    return html_grid(html,document_id="doc1",page_number=1,table_id="t1")


def raw(blocks):
    return {"schema":"docvortex.middle","schema_version":"2.0","pages":[{"page_idx":0,"blocks":blocks}]}


def test_explicit_grid_keeps_blank_entities_inline_and_multiline_text():
    result=grid('<table><tbody><tr><th><b>tiếng</b>&nbsp;Việt<br>20</th><td></td></tr></tbody></table>')
    assert result["rows"]==1 and result["columns"]==2
    assert result["cells"][0]["text"]=="tiếng\xa0Việt\n20"
    assert result["cells"][1]["text"]==""


def test_rowspan_colspan_are_preserved_without_fill_cells():
    result=grid('<table><tr><td rowspan="2">A</td><td colspan="2">B</td></tr><tr><td>C</td><td>D</td></tr></table>')
    assert result["rows"]==2 and result["columns"]==3 and len(result["cells"])==4
    assert result["cells"][2]["column"]==1
    assert result["cells"][0]["rowspan"]==2


@pytest.mark.parametrize("html",[
    'A | B\n---|---\n1|2',
    '<table><tr><td>A',
    '<table><tr><td>A</td></tr><tr><td>B</td><td>C</td></tr></table>',
    '<table><tr><td rowspan="3">A</td></tr></table>',
    '<table><tr><td rowspan="0">A</td></tr></table>',
    '<table><tr><td><table></table></td></tr></table>',
    '<table><tr><td><sup>2</sup></td></tr></table>',
    '<table><tr><td><img src="x"></td></tr></table>',
    '<table><caption>Visible caption</caption><tr><td>A</td></tr></table>',
    '<table><tr><td>A</th></tr></table>',
    '<table><tr><td>A</td></tr></table><table><tr><td>B</td></tr></table>',
])
def test_unsupported_or_malformed_structure_not_repaired(html):
    with pytest.raises(UnsupportedTable):
        grid(html)


def test_script_style_not_in_cell_text():
    result=grid('<table><tr><td>A<script>do something</script><style>bad</style>B</td></tr></table>')
    assert result["cells"][0]["text"]=="AB"


def test_mineru_preserves_raw_and_registers_only_explicit_table_block():
    document=raw([{"type":"table","bbox":[0.1,0.2,0.8,0.6],
        "content":[{"type":"table","content":"<table><tr><td>20</td></tr></table>"}]}])
    result,registration=mineru_table(document,document_id="doc1",page_number=1,table_id="t1")
    assert result[0]["cells"][0]["text"]=="20"
    assert registration["raw_block_position"]==0
    assert "row" not in document["pages"][0]["blocks"][0]


def test_no_table_is_detection_miss_but_ambiguous_tables_are_not_dropped():
    args={"document_id":"doc1","page_number":1,"table_id":"t1"}
    result,_=mineru_table(raw([{"type":"text","content":[]}]),**args)
    assert result==[]
    with pytest.raises(UnsupportedTable,match="Multiple"):
        mineru_table(raw([{"type":"table"},{"type":"table"}]),**args)
    with pytest.raises(UnsupportedTable,match="HTML"):
        mineru_table(raw([{"type":"table","content":[{"content":"20 21"}]}]),**args)


def saved_files(tmp_path,html='<table><tr><td>20</td></tr></table>'):
    import json
    from ai.evaluation.dataset import sha256
    source=tmp_path/'source.pdf'
    source.write_bytes(b'source fixture')
    reference=tmp_path/'reference.json'
    reference.write_text(json.dumps({'version':'scanofy.table-reference.v1','review_status':'assistant_visual','human_review':'pending',
        'tables':[{**grid('<table><tr><td>20</td></tr></table>'),'source_file':'source.pdf','source_sha256':sha256(source),
            'evidence_file':'source.pdf','evidence_sha256':sha256(source)}]}),encoding='utf-8')
    data=raw([{'type':'table','content':[{'type':'table_body','content':html}]}])
    data['_scanofy']={'source_engine':'mineru','source_sha256':sha256(source),'source_version':'fixture'}
    path=tmp_path/'raw.json'
    path.write_text(json.dumps(data),encoding='utf-8')
    return reference,path,data


def test_saved_import_binds_source_and_keeps_raw_unchanged(tmp_path):
    from ai.evaluation.table_import import import_mineru_files
    reference,path,_=saved_files(tmp_path)
    before=path.read_bytes()
    result=import_mineru_files(reference,[path],tmp_path/'out')
    assert result['engines'][0]['score']['structure']['f1']==1
    assert all(row['score'] is None for row in result['engines'][1:])
    assert path.read_bytes()==before
    with pytest.raises(FileExistsError):
        import_mineru_files(reference,[path],tmp_path/'out')


@pytest.mark.parametrize('change',['missing','duplicate','wrong_source','wrong_engine'])
def test_missing_or_wrong_raw_not_silently_scored(tmp_path,change):
    import json
    from ai.evaluation.table_import import import_mineru_files
    reference,path,data=saved_files(tmp_path)
    paths=[path]
    if change=='missing':
        paths=[]
    elif change=='duplicate':
        paths=[path,path]
    elif change=='wrong_source':
        data['_scanofy']['source_sha256']='other-input'
    else:
        data['_scanofy']['source_engine']='vintern'
    path.write_text(json.dumps(data),encoding='utf-8')
    with pytest.raises(ValueError):
        import_mineru_files(reference,paths,tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_unconvertible_raw_has_no_fake_zero_or_partial_score(tmp_path):
    from ai.evaluation.table_import import import_mineru_files
    reference,path,_=saved_files(tmp_path,'<table><tr><td>unclosed')
    result=import_mineru_files(reference,[path],tmp_path/'out')
    assert result['engines'][0]['status']=='unsupported_structure'
    assert result['engines'][0]['score'] is None
    assert not (tmp_path/'out/predictions.json').exists()


def test_cli_imports_saved_output_without_inference(tmp_path,monkeypatch):
    from ai.evaluation.__main__ import main
    reference,path,_=saved_files(tmp_path)
    monkeypatch.setattr(sys,'argv',['eval','import-mineru-tables','--reference',str(reference),
        '--raw-output',str(path),'--output',str(tmp_path/'out')])
    assert main()==0
    assert (tmp_path/'out/comparison/report.md').exists()


def paddle_raw(html='<table><tr><td>20</td></tr></table>'):
    return {'schema':'scanofy.paddle-table.v1','engine':'paddleocr',
        'pages':[{'page_number':1,'result':{'table_res_list':[{'pred_html':html}]}}]}


def test_native_paddle_grid_missing_detection_and_no_text_grid_inference():
    from ai.evaluation.table_import import paddle_table
    args={'document_id':'doc1','page_number':1,'table_id':'t1'}
    data=paddle_raw()
    grids,_=paddle_table(data,**args)
    assert grids[0]['cells'][0]['text']=='20'
    data['pages'][0]['result']['table_res_list']=[]
    assert paddle_table(data,**args)[0]==[]
    data['pages'][0]['result']['table_res_list']=[{'rec_texts':['20']}]
    with pytest.raises(UnsupportedTable,match='HTML'):
        paddle_table(data,**args)
    data['pages'][0]['result']['table_res_list']=[{},{}]
    with pytest.raises(UnsupportedTable,match='Multiple'):
        paddle_table(data,**args)


def test_paddle_saved_import_and_cli_keep_source_binding(tmp_path,monkeypatch):
    import json
    from ai.evaluation.__main__ import main
    reference,path,mineru=saved_files(tmp_path)
    data=paddle_raw()
    data.update(source_sha256=mineru['_scanofy']['source_sha256'],metadata={'packages':{'paddleocr':'fixture'}})
    path.write_text(json.dumps(data),encoding='utf-8')
    monkeypatch.setattr(sys,'argv',['eval','import-paddle-tables','--reference',str(reference),
        '--raw-output',str(path),'--output',str(tmp_path/'out')])
    assert main()==0
    result=json.loads((tmp_path/'out/comparison/table-comparison.json').read_text(encoding='utf-8'))
    assert result['engines'][1]['score']['structure']['f1']==1
    assert result['engines'][0]['score'] is None


def test_paddle_wrong_metadata_rejected_before_output(tmp_path):
    import json
    from ai.evaluation.table_import import import_paddle_files
    reference,path,_=saved_files(tmp_path)
    data=paddle_raw()
    data['metadata']=None
    path.write_text(json.dumps(data),encoding='utf-8')
    with pytest.raises(ValueError,match='metadata'):
        import_paddle_files(reference,[path],tmp_path/'out')
    assert not (tmp_path/'out').exists()


def chandra_raw(html):
    return {'schema':'scanofy.vision.v1','engine':'chandra','metadata':{'model':'chandra-ocr-2-q4-k-m'},
        'pages':[{'page_number':1,'response_text':html}]}


def test_chandra_layout_html_keeps_cells_and_entities():
    from ai.evaluation.table_import import chandra_table
    data=chandra_raw('<div data-label="Table"><table><tr><td>A &amp; B</td><td></td></tr></table></div>')
    grids,_=chandra_table(data,document_id='doc1',page_number=1,table_id='t1')
    assert grids[0]['cells'][0]['text']=='A & B'
    assert grids[0]['cells'][1]['text']==''


@pytest.mark.parametrize('html',[
    'Only words, no explicit grid',
    '<div data-label="Table">20 21</div>',
    '<div><table><tr><td>A</td></tr>',
    '<table><tr><td>A</td></tr></table><table><tr><td>B</td></tr></table>',
    '<table><tr><td><table><tr><td>nested</td></tr></table></td></tr></table>',
])
def test_chandra_unsupported_html_not_inferred_or_selected(html):
    from ai.evaluation.table_import import chandra_table
    with pytest.raises(UnsupportedTable):
        chandra_table(chandra_raw(html),document_id='doc1',page_number=1,table_id='t1')


def test_chandra_native_layout_without_table_is_detection_miss():
    from ai.evaluation.table_import import chandra_table
    result,_=chandra_table(chandra_raw('<div data-label><p>No table detected</p></div>'),
        document_id='doc1',page_number=1,table_id='t1')
    assert result==[]


def test_chandra_cli_requires_explicit_q4_identity(tmp_path,monkeypatch):
    import json
    from ai.evaluation.__main__ import main
    from ai.evaluation.table_import import import_chandra_files
    reference,path,mineru=saved_files(tmp_path)
    data=chandra_raw('<div data-label="Table"><table><tr><td>20</td></tr></table></div>')
    data['_scanofy']={**mineru['_scanofy'],'source_engine':'chandra','source_version':'chandra-ocr-2-q4-k-m'}
    path.write_text(json.dumps(data),encoding='utf-8')
    monkeypatch.setattr(sys,'argv',['eval','import-chandra-tables','--reference',str(reference),
        '--raw-output',str(path),'--output',str(tmp_path/'out')])
    assert main()==0
    report=json.loads((tmp_path/'out/comparison/table-comparison.json').read_text(encoding='utf-8'))
    assert report['engines'][3]['score']['variant']=='chandra_ocr2_q4_k_m_cpu'
    data['metadata']['model']='chandra-original'
    path.write_text(json.dumps(data),encoding='utf-8')
    with pytest.raises(ValueError,match='Q4'):
        import_chandra_files(reference,[path],tmp_path/'wrong-variant')

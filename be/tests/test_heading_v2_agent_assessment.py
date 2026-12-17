"""Assistant assessment stays separate from formal human-validated test releases."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'ai'))
from heading_levels.v2.agent_assessment import inputs, assess, criteria
from heading_levels.v2.data import VERSION, digest, file_hash, write


def fixture(root):
    pdf = root/'sources/new.pdf'
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b'%PDF-1.4 fixture')
    s = dict(source_id='new', family_id='new-family', domain='paper', layout='two-column', pages=[1],
             file='sources/new.pdf', sha256=file_hash(pdf), annotation='annotations/new.json')
    m = dict(version=VERSION, dataset_id='new-test', sources=[s])
    write(root/'manifest.json', m)
    write(root/'split.json', dict(version=VERSION, manifest_sha256=digest(m), assignments={'new':'test'}))
    nodes = [dict(id='h', role='section_heading', text='1. Mục', depth=1, parent_id=None,
                  regions=[dict(page=1,bbox=[.1,.1,.8,.15])])]
    a = dict(version=VERSION, source_id='new', source_sha256=s['sha256'], status='reviewed', complete=True,
             annotator='Codex', reviewer='Codex-self-review', independent_review=False, nodes=nodes,
             review_events=[dict(kind='assistant_source_review',human_declared=False,pages=[1],
                                 source_sha256=s['sha256'],nodes_sha256=digest(nodes))])
    write(root/s['annotation'], a)
    frozen = dict(excluded=dict(families=[],parent_sha256=[]),protocol=dict(engines_in_scope=['mineru','paddleocr']))
    return s,a,frozen


def test_assistant_labels_are_accepted_only_in_explicit_nonformal_assessment(tmp_path):
    s,a,frozen=fixture(tmp_path)
    manifest,cohorts=inputs(tmp_path,frozen)
    assert len(manifest['sources'])==1 and len(cohorts)==2
    assert all(c['normalized'] is None for c in cohorts)  # absent scheduled outputs remain in denominator
    assert not (tmp_path/'test-lock.json').exists()


@pytest.mark.parametrize('change',['draft','stale','fake-independent','false-human','wrong-source'])
def test_assessment_refuses_uncurated_or_misrepresented_labels(tmp_path,change):
    s,a,frozen=fixture(tmp_path)
    if change=='draft': a.update(status='draft',complete=False)
    elif change=='stale': a['nodes'][0]['text']='Changed after audit'
    elif change=='fake-independent': a['independent_review']=True
    elif change=='false-human': a['review_events'][0]['human_declared']=True
    else: a['review_events'][0]['source_sha256']='wrong'
    write(tmp_path/s['annotation'],a)
    with pytest.raises(ValueError):inputs(tmp_path,frozen)


def test_exposure_cannot_be_silently_reopened(tmp_path):
    root=tmp_path/'data'
    write(root/'reports/assessment-exposure.json',dict(scores_opened=True))
    with pytest.raises(ValueError,match='already exists/opened'):
        assess(root,tmp_path/'freeze',tmp_path/'result')
    assert not (tmp_path/'result').exists()


def test_pre_registered_thresholds_are_checked_without_changing_protocol():
    reference=dict(parent_accuracy=.5,f1=.8)
    summary=dict(B2_v1_integrated=dict(per_engine=dict(mineru=reference,paddleocr=reference)),
                 hybrid_r1=dict(per_engine=dict(mineru=dict(parent_accuracy=.49,f1=.795),
                                               paddleocr=dict(parent_accuracy=.56,f1=.7))))
    assert criteria(summary)['numerical_criteria_met']
    summary['hybrid_r1']['per_engine']['mineru']['f1']=.78
    assert not criteria(summary)['numerical_criteria_met']

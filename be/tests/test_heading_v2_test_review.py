"""Release cannot open frozen test scores with draft, fabricated or stale review evidence."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'ai'))
from heading_levels.v2.data import VERSION, digest, file_hash, read, write
from heading_levels.v2 import test_review as review


def source():
    return dict(source_id='new', sha256='a'*64, pages=[1, 2], family_id='new-family', domain='paper',
                layout='two-column', file='sources/new.pdf', annotation='annotations/new.json')


def reviewed():
    s = source()
    nodes = [dict(id='intro', role='section_heading', text='1. Giới thiệu', depth=1, parent_id=None,
                  regions=[dict(page=1, bbox=[.1, .1, .5, .2])])]
    events = [dict(kind='human_source_review', reviewer_name=name, human_declared=True,
        source_sha256=s['sha256'], pages=s['pages'], nodes_sha256=digest(nodes)) for name in ('Nguyễn Văn A', 'Trần Thị B')]
    return dict(version=VERSION, source_id='new', source_sha256=s['sha256'], status='independent_review',
        independent_review=True, annotator='Nguyễn Văn A', reviewer='Trần Thị B', complete=True,
        reviewed_pages=[1, 2], nodes=nodes, review_events=events)


def alignment():
    a = dict(links=[dict(node_id='intro', block_ids=['b1'], relation='one_to_one', status='reviewed')],
             negatives_reviewed=True, annotation_sha256='x', normalized_sha256='y')
    a['review_receipt'] = dict(kind='human_alignment_review', reviewer_name='Nguyễn Văn A', human_declared=True,
        pages=[1, 2], annotation_sha256='x', normalized_sha256='y', links_sha256=digest(a['links']))
    return a


def test_real_two_person_receipts_cover_current_nodes():
    assert len(review.source_receipts(reviewed(), source())) == 2


@pytest.mark.parametrize('case', ['absent', 'agent', 'same-person', 'partial-pages', 'stale-nodes', 'false-declaration'])
def test_source_review_rejects_unreliable_evidence(case):
    a = reviewed()
    if case == 'absent':
        a['review_events'] = []
    elif case == 'agent':
        a['review_events'][1]['reviewer_name'] = 'Claude review'
    elif case == 'same-person':
        a['review_events'][1]['reviewer_name'] = 'NGUYỄN VĂN A'
    elif case == 'partial-pages':
        a['review_events'][1]['pages'] = [1]
    elif case == 'stale-nodes':
        a['nodes'][0]['text'] = 'Changed after review'
    else:
        a['review_events'][1]['human_declared'] = False
    with pytest.raises(ValueError):
        review.source_receipts(a, source())


def test_first_human_pass_can_be_imported_but_is_not_final_ready():
    a = reviewed()
    a.update(status='reviewed', independent_review=False, reviewer='Nguyễn Văn A')
    a['review_events'] = a['review_events'][:1]
    assert len(review.source_receipts(a, source(), require_two=False)) == 1
    with pytest.raises(ValueError, match='2 distinct'):
        review.source_receipts(a, source())


@pytest.mark.parametrize('case', ['negative-pages', 'stale-links', 'ambiguous', 'annotation-hash'])
def test_alignment_receipt_rejects_unreviewed_or_stale_mapping(case):
    a = alignment()
    if case == 'negative-pages':
        a['negatives_reviewed'] = False
    elif case == 'stale-links':
        a['links'][0]['block_ids'] = ['b2']
    elif case == 'ambiguous':
        a['links'][0]['relation'] = 'ambiguous'
    else:
        a['annotation_sha256'] = 'changed'
    with pytest.raises(ValueError):
        review.alignment_receipt(a, source())


def test_alignment_current_receipt_is_accepted():
    assert review.alignment_receipt(alignment(), source())['human_declared']


def test_hash_check_rejects_modified_ocr_before_review_or_scoring(tmp_path):
    s = source()
    normalized = dict(pages=[], blocks=[])
    record = dict(source_sha256=s['sha256'], normalized_sha256=digest(normalized))
    write(tmp_path / 'normalized.json', normalized)
    assert review.normalized_run(tmp_path, s, tmp_path / 'record.json', record) == normalized
    write(tmp_path / 'normalized.json', dict(pages=[], blocks=[dict(id='injected')]))
    with pytest.raises(ValueError, match='content hash'):
        review.normalized_run(tmp_path, s, tmp_path / 'record.json', record)


def test_finish_does_not_create_lock_or_open_scores_when_human_review_pending(tmp_path, monkeypatch):
    monkeypatch.setattr(review, 'audit', lambda *a: dict(formal_ready=False, blockers=['human review pending']))
    output = tmp_path / 'scores'
    with pytest.raises(ValueError, match='Formal scoring blocked'):
        review.finish(tmp_path / 'dataset', tmp_path / 'freeze', output)
    assert not output.exists()
    assert not (tmp_path / 'dataset/test-lock.json').exists()


def test_accept_rejects_invalid_batch_without_changing_first_annotation(tmp_path):
    s = source()
    target = tmp_path / 'sources/new.pdf'
    target.parent.mkdir()
    target.write_bytes(b'%PDF-1.4 source fixture')
    s['sha256'] = file_hash(target)
    write(tmp_path / 'manifest.json', dict(version=VERSION, dataset_id='test', sources=[s]))
    draft = reviewed()
    draft.update(source_sha256=s['sha256'], status='draft', complete=False, reviewer=None, review_events=[])
    write(tmp_path / s['annotation'], draft)
    incoming = reviewed()
    incoming['source_sha256'] = s['sha256']
    for event in incoming['review_events']:
        event['source_sha256'] = s['sha256']
    submissions = tmp_path / 'submissions'
    write(submissions / 'a.json', incoming)
    write(submissions / 'b.json', dict(incoming, review_events=[]))
    with pytest.raises(ValueError):
        review.accept(tmp_path, submissions)
    assert read(tmp_path / s['annotation']) == draft


def test_exposed_assistant_assessment_is_never_relabelled_a_fresh_blind_test(tmp_path,monkeypatch):
    from heading_levels.v2 import final_test
    s=source()
    target=tmp_path/'sources/new.pdf'
    target.parent.mkdir()
    target.write_bytes(b'%PDF-1.4 source fixture')
    s['sha256']=file_hash(target)
    manifest=dict(version=VERSION,dataset_id='new-test',sources=[s])
    write(tmp_path/'manifest.json',manifest)
    write(tmp_path/'split.json',dict(version=VERSION,manifest_sha256=digest(manifest),assignments={'new':'test'}))
    annotation=reviewed()
    annotation['source_sha256']=s['sha256']
    for event in annotation['review_events']:event['source_sha256']=s['sha256']
    write(tmp_path/s['annotation'],annotation)
    monkeypatch.setattr(final_test,'verify_freeze',lambda path:dict(excluded=dict(families=[],parent_sha256=[])))
    assert review.audit(tmp_path,tmp_path/'freeze')['formal_ready']
    write(tmp_path/'reports/assessment-exposure.json',dict(scores_opened=True,formal_test=False))
    status=review.audit(tmp_path,tmp_path/'freeze')
    assert not status['formal_ready']
    assert any('not a fresh blind test' in b for b in status['blockers'])

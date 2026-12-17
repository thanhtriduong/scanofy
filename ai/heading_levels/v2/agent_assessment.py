"""Assess frozen models on held-out sources with explicitly assistant-reviewed labels.

This is a separately named, non-formal assessment. It neither relaxes the human
release gate nor claims independent ground truth. Inputs are snapshotted before
predictions; an exposure record prevents silently presenting the sources as a
fresh blind test afterwards. No training or model selection occurs here.
"""
from collections import Counter
from datetime import datetime, timezone
import html
import os
from pathlib import Path
import pickle
import time

from .alignment import ordered, validate_alignment
from .compare import FoldBooster, bootstrap_delta
from .data import digest, file_hash, load_manifest, read, validate_annotation, validate_split, write
from .final_test import lock_state, methods, verify_freeze
from .pipeline import macro_metrics, score_source
from .pilot_study import error_rows
from .test_review import inference_directory, latest_runs, normalized_run


def inputs(root, frozen):
    manifest = load_manifest(root)
    split = validate_split(manifest, read(root / 'split.json'))
    if set(split['assignments']) != {s['source_id'] for s in manifest['sources']} or set(split['assignments'].values()) != {'test'}:
        raise ValueError('Held-out revision must contain only its test sources')
    cohorts = []
    for source in manifest['sources']:
        if (source.get('development_only') or source['family_id'] in frozen['excluded']['families']
                or (source.get('parent_sha256') or source['sha256']) in frozen['excluded']['parent_sha256']):
            raise ValueError('Held-out source overlaps development')
        annotation = validate_annotation(read(root / source['annotation']), source)
        if annotation['status'] != 'reviewed' or not annotation['complete'] or annotation.get('independent_review'):
            raise ValueError('This assessment requires complete, explicitly non-independent reviewed labels')
        reviews = annotation.get('review_events', [])
        if (not reviews or reviews[-1].get('kind') != 'assistant_source_review'
                or reviews[-1].get('human_declared') is not False
                or reviews[-1].get('source_sha256') != source['sha256']
                or reviews[-1].get('nodes_sha256') != digest(annotation['nodes'])
                or reviews[-1].get('pages') != source['pages']):
            raise ValueError('Missing/stale assistant source-review evidence')
        for engine, path, record in latest_runs(root, source, frozen['protocol']['engines_in_scope']):
            normalized, alignment = None, {'links': []}
            if record and record['status'] == 'completed':
                normalized = normalized_run(root, source, path, record)
                target = root / 'alignments' / source['source_id'] / f'{record["run_id"]}.json'
                alignment = validate_alignment(read(target), annotation, normalized)
                receipt = alignment.get('review_receipt', {})
                if (any(l['status'] != 'reviewed' or l['relation'] == 'ambiguous' for l in alignment['links'])
                        or not alignment.get('negatives_reviewed') or alignment.get('independent_review')
                        or receipt.get('kind') != 'assistant_alignment_review'
                        or receipt.get('human_declared') is not False
                        or receipt.get('annotation_sha256') != alignment['annotation_sha256']
                        or receipt.get('normalized_sha256') != alignment['normalized_sha256']
                        or receipt.get('links_sha256') != digest(alignment['links'])
                        or receipt.get('pages') != source['pages']):
                    raise ValueError('Missing/stale assistant alignment audit')
            cohorts.append(dict(source=source, engine=engine, record=record,
                                annotation=annotation, normalized=normalized, alignment=alignment))
    return manifest, cohorts


def frozen_methods(record, freeze_dir):
    models = {'candidate': FoldBooster(Path(record['candidate']['directory']))}
    for learner in ('logistic', 'random_forest'):
        with open(freeze_dir / f'{learner}.pkl', 'rb') as handle:
            models[learner] = pickle.load(handle)
    return methods(models)


def criteria(summary):
    hybrid, reference = summary['hybrid_r1']['per_engine'], summary['B2_v1_integrated']['per_engine']
    checks = dict(
        paddle_parent_gain_at_least_005=hybrid['paddleocr']['parent_accuracy'] >= reference['paddleocr']['parent_accuracy'] + .05,
        mineru_parent_drop_at_most_002=hybrid['mineru']['parent_accuracy'] >= reference['mineru']['parent_accuracy'] - .02,
        mineru_f1_drop_at_most_001=hybrid['mineru']['f1'] >= reference['mineru']['f1'] - .01)
    return dict(checks=checks, numerical_criteria_met=all(checks.values()),
                interpretation='Numerical check of the pre-frozen criteria only; labels are not independently reviewed.')


def assess(root, freeze_dir, output):
    root, freeze_dir, output = (Path(p).resolve() for p in (root, freeze_dir, output))
    exposure = root / 'reports/assessment-exposure.json'
    if output.exists() or exposure.exists():
        raise ValueError('An assessment already exists/opened; preserve evidence and do not silently rescore')
    with inference_directory():
        frozen = verify_freeze(freeze_dir)
        manifest, cohorts = inputs(root, frozen)
        state = lock_state(root)
        output.mkdir(parents=True)
        lock = dict(created_utc=datetime.now(timezone.utc).isoformat(), mode='heldout_assistant_reviewed',
            formal_test=False, independent_labels=False, freeze_sha256=digest(frozen), state=state,
            assessment_code_sha256=file_hash(Path(__file__)), models_retuned=False,
            authorization='User requested assistant to check and complete all remaining work; assistant review is explicitly disclosed.')
        write(output / 'assessment-lock.json', lock)
        write(output / 'manifest-snapshot.json', manifest)
        for cohort in cohorts:
            key, engine = cohort['source']['source_id'], cohort['engine']
            write(output / 'annotations' / f'{key}.json', cohort['annotation'])
            if cohort['normalized'] is not None:
                write(output / 'inputs' / key / engine / 'normalized.json', cohort['normalized'])
                write(output / 'inputs' / key / engine / 'alignment.json', cohort['alignment'])
                write(output / 'inputs' / key / engine / 'record.json', cohort['record'])
        # The same frozen functions and boosters as the formal scorer, but no formal-test flag/lock.
        arms = frozen_methods(frozen, freeze_dir)
        write(exposure, dict(opened_utc=datetime.now(timezone.utc).isoformat(), output=str(output),
            freeze_sha256=digest(frozen), label_state_sha256=digest(state), mode=lock['mode'],
            scores_opened=True, formal_test=False, independent_labels=False,
            note='Do not call these sources a fresh blind test or use them for tuning and then claim held-out confirmation.'))
        records, errors, coverage = [], [], []
        try:
            for cohort in cohorts:
                source, engine, record = cohort['source'], cohort['engine'], cohort['record']
                annotation, normalized, alignment = cohort['annotation'], cohort['normalized'], cohort['alignment']
                base = dict(source_id=source['source_id'], family_id=source['family_id'], domain=source['domain'],
                    engine=engine, run_id=record['run_id'] if record else None, status=record['status'] if record else 'not_run')
                coverage.append({**base, 'heading_relations': dict(Counter(l['relation'] for l in alignment['links']
                    if next(n for n in annotation['nodes'] if n['id'] == l['node_id'])['role'] == 'section_heading'))})
                for name, predict in arms.items():
                    started = time.perf_counter()
                    predictions = predict(normalized) if normalized is not None else []
                    seconds = time.perf_counter() - started
                    order = {b['id']: i for i, b in enumerate(ordered(normalized))} if normalized else {}
                    if (any(p['block_id'] not in order for p in predictions)
                            or len({p['block_id'] for p in predictions}) != len(predictions)):
                        raise ValueError('Prediction IDs must be unique and belong to the OCR output')
                    predictions = sorted(predictions, key=lambda p: order[p['block_id']])
                    sequence = [(p['block_id'], p['level']) for p in predictions]
                    write(output / 'predictions' / source['source_id'] / engine / f'{name}.json', predictions)
                    records.append({**base, 'variant': name, 'seconds': seconds,
                                    **score_source(annotation, alignment, sequence)})
                    if normalized:
                        errors += [{**e, 'engine': engine} for e in error_rows(source, annotation, alignment, normalized, predictions, name, -1)]
            if lock_state(root) != state:
                raise ValueError('Label/run inputs changed while predictions were being computed')
            verify_freeze(freeze_dir)
            inputs(root, frozen)  # Re-verify actual normalized files as well, not only record hashes.
            summary = {}
            for name in arms:
                chosen = [r for r in records if r['variant'] == name]
                summary[name] = dict(
                    per_engine={e: macro_metrics([r for r in chosen if r['engine'] == e]) for e in frozen['protocol']['engines_in_scope']},
                    per_domain={d: macro_metrics([r for r in chosen if r['domain'] == d]) for d in sorted({r['domain'] for r in chosen})},
                    per_family={f: macro_metrics([r for r in chosen if r['family_id'] == f]) for f in sorted({r['family_id'] for r in chosen})},
                    errors=dict(Counter(e['kind'] for e in errors if e['variant'] == name)))
            deltas = {name: {e: {k: bootstrap_delta(records, name, 'B2_v1_integrated', e, k)
                        for k in ('parent_accuracy', 'f1')} for e in frozen['protocol']['engines_in_scope']}
                        for name in arms if name != 'B2_v1_integrated'}
            result = dict(mode=lock['mode'], formal_test=False, independent_labels=False, deployment_approved=False,
                models_retuned=False, freeze_sha256=digest(frozen), lock_sha256=digest(lock), sources=len(manifest['sources']),
                families=len({s['family_id'] for s in manifest['sources']}), pages=sum(len(s['pages']) for s in manifest['sources']),
                observed_headings=sum(n['role'] == 'section_heading' and not n.get('context_only')
                    for s in manifest['sources'] for n in read(root / s['annotation'])['nodes']),
                coverage=coverage, summary=summary, deltas_vs_B2=deltas, criteria=criteria(summary),
                protocol=frozen['protocol'], input_state_unchanged=True,
                caution='Source families were held out from training; labels/alignment were reviewed by the same assistant. '
                        'Only 5 families, no textbook domain. This is not independent human validation or a new development set for silent tuning.')
            write(output / 'records.json', records)
            write(output / 'errors.json', errors)
            write(output / 'assessment.json', result)
            report(output, result)
            demo(output, root, manifest, cohorts)
            return result
        except Exception as exc:
            write(output / 'FAILED.json', dict(error=str(exc), scores_may_have_been_opened=True,
                                              formal_test=False, independent_labels=False))
            raise


def number(value):
    return f'{value:.3f}'.replace('.', ',') if value is not None else '—'


def report(output, result):
    lines = ['# LightGBM v2 — đánh giá trên 5 nguồn giữ ngoài', '',
        '**Nhãn và alignment do trợ lý kiểm tra; chưa có hai người duyệt độc lập. Đây không phải test nghiệm thu chính thức.**', '',
        f'Phạm vi: {result["sources"]} nguồn, {result["pages"]} trang, {result["families"]} family, '
        f'{result["observed_headings"]} heading nguồn; MinerU và PaddleOCR. Hai legal scan, hai bài báo hai cột, một báo cáo. Không có SGK.', '',
        'Model, feature, adapter, ghép fragment và tiêu chí giữ đúng freeze-r1. Nhãn/alignment và input được khóa snapshot trước prediction; không huấn luyện lại hoặc đổi ngưỡng sau khi xem điểm.', '',
        '## Kết quả macro theo family', '', '| Phương pháp | Engine | F1 heading | Đúng cấp | Đúng cha |', '|---|---|---:|---:|---:|']
    for name, stats in result['summary'].items():
        for engine, score in stats['per_engine'].items():
            lines.append(f'| {name} | {engine} | {number(score["f1"])} | {number(score["level_accuracy"])} | {number(score["parent_accuracy"])} |')
    lines += ['', 'Đúng cấp/đúng cha dùng mẫu số heading nguồn (heading bị bỏ vẫn tính sai); không chỉ chấm trên heading đã nhận ra. '
              'Các abstract bị gộp vào body vẫn giữ trong mẫu số và báo lỗi segmentation riêng.', '',
              '## Tiêu chí đặt trước cho hybrid_r1', '']
    for key, value in result['criteria']['checks'].items():
        lines.append(f'- `{key}`: {"đạt về số học" if value else "chưa đạt"}.')
    lines += ['', 'Đây là kiểm tra số học theo tiêu chí đã freeze, không phải xác nhận thống kê hoặc điều kiện học phần.', '',
              '## Kết quả theo loại tài liệu', '', '| Model | Miền | F1 | Đúng cấp | Đúng cha |', '|---|---|---:|---:|---:|']
    for name in ('B2_v1_integrated', 'candidate_v2', 'hybrid_r1', 'logistic'):
        for domain, score in result['summary'][name]['per_domain'].items():
            lines.append(f'| {name} | {domain} | {number(score["f1"])} | {number(score["level_accuracy"])} | {number(score["parent_accuracy"])} |')
    lines += ['', '## Nhóm lỗi', '', '| Model | Loại lỗi | Số lượt |', '|---|---|---:|']
    for name in ('B2_v1_integrated', 'candidate_v2', 'hybrid_r1', 'logistic'):
        for kind, count in result['summary'][name]['errors'].items():
            lines.append(f'| {name} | {kind} | {count} |')
    lines += ['', 'Một heading có thể vừa sai cấp vừa sai cha; không cộng các nhóm thành tổng lỗi độc lập.', '',
              '## Phạm vi kết luận', '',
              '- Đây là một đợt đánh giá model đã freeze trên nguồn chưa dùng huấn luyện, với GT tự kiểm của trợ lý. Không gọi là nhãn độc lập hoặc test mù có hai người gán.',
              '- Khoảng bootstrap trong assessment.json chỉ mô tả 5 family; không có bằng chứng cho SGK, cấp 4 hoặc Vintern/Chandra.',
              '- Không thay model production hoặc chọn lại thuật toán bằng các điểm này. Nếu dùng lỗi để cải tiến, phải coi nguồn này đã được xem và cần nguồn mới cho xác nhận tiếp.',
              '- Demo index.html dùng các prediction đã lưu của chính lượt này; không chạy lại model để dựng giao diện.',
              '- records.json lưu timing từng lần gọi, không gồm OCR; không phải benchmark warm latency kiểm soát chặt.', '',
              '## Artifacts', '', 'assessment-lock.json, annotations/, inputs/, predictions/, records.json, errors.json, assessment.json và index.html.']
    (output / 'REPORT.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')


def demo(output, root, manifest, cohorts):
    from .demo import outline, predicted_tree
    sections = []
    for cohort in cohorts:
        source, engine = cohort['source'], cohort['engine']
        if cohort['normalized'] is None:
            continue
        annotation, normalized, alignment = cohort['annotation'], cohort['normalized'], cohort['alignment']
        columns = ['<div><h3>Nhãn nguồn tự kiểm</h3><ul>'+outline(annotation)+'</ul></div>']
        for name in ('B2_v1_integrated', 'candidate_v2', 'hybrid_r1', 'logistic'):
            predictions = read(output / 'predictions' / source['source_id'] / engine / f'{name}.json')
            sequence = [(p['block_id'], p['level']) for p in predictions]
            score = score_source(annotation, alignment, sequence)
            columns.append('<div><h3>'+name+'</h3><p>F1 '+number(score['f1'])+'; đúng cha '+number(score['parent_accuracy'])+'</p><ul>'
                           +predicted_tree(normalized, sequence, annotation, alignment)+'</ul></div>')
        pages = ' '.join('<a href="'+Path(os.path.relpath(root/'review'/source['source_id']/f'page-{p}.png', output)).as_posix()
                         +'" target="_blank">Trang '+str(p)+'</a>' for p in source['pages'])
        sections.append('<section><h2>'+html.escape(source['source_id'])+' — '+engine+'</h2><p>'+pages+'</p><div class="cols">'+''.join(columns)+'</div></section>')
    (output/'index.html').write_text('''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Đánh giá v2 trên nguồn giữ ngoài — nhãn tự kiểm</title>
<style>body{font:15px system-ui;margin:24px;color:#172b43}.notice{padding:18px;background:#fff1cf;border:1px solid #a77215}.cols{display:grid;grid-template-columns:repeat(5,minmax(250px,1fr));gap:15px;overflow:auto}section{border-top:2px solid #bbc;margin-top:25px;padding:10px}ul{padding:0;list-style:none}li{margin:7px 0}.ok{color:#176c2f}.partial{color:#956000}.bad{color:#b3261e}h3{font-size:16px}small{display:block}</style>
<h1>Đối chiếu cây trên 5 nguồn giữ ngoài</h1><p class="notice"><b>Nhãn do trợ lý tự kiểm, chưa duyệt độc lập.</b> Model/adapter/ghép giữ nguyên cấu hình freeze-r1; tất cả hình cây lấy từ prediction đã lưu, không chạy lại để chọn kết quả. ✓ đúng cấp và cha; ≈ sai cấp/cha; ✗ thừa.</p><p><a href="REPORT.md">Báo cáo số liệu</a></p>'''+''.join(sections)+'</html>', encoding='utf-8')


if __name__ == '__main__':
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('freeze', type=Path)
    parser.add_argument('output', type=Path)
    a = parser.parse_args()
    result = assess(a.root, a.freeze, a.output)
    print(json.dumps({k: result[k] for k in ('mode','formal_test','independent_labels','sources','observed_headings','criteria','summary')}, ensure_ascii=False, indent=2))

"""Manual paid Groq grounding check. Synthetic sources, private SQLite, no retries."""


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-live', action='store_true', required=True)
    parser.add_argument('--pause-seconds', type=float, default=30)
    args = parser.parse_args()
    if not 0 <= args.pause_seconds <= 60:
        parser.error('pause-seconds must be between 0 and 60')
    import asyncio
    import json
    import os
    from pathlib import Path
    import sys
    from uuid import uuid4

    root = Path(__file__).resolve().parents[2]
    runtime = root / 'tmp' / f'grounded-learning-live-{uuid4()}'
    runtime.mkdir(parents=True)
    os.environ['DATABASE_URL'] = 'sqlite:///' + (runtime / 'smoke.db').as_posix()
    os.environ['WORKER_LOCK_DIR'] = str(runtime / 'locks')
    sys.path.insert(0, str(root / 'be'))
    import httpx
    from sqlalchemy import select, func
    import app.models  # noqa: F401
    from app.core.config import get_settings
    from app.db.session import Base, SessionLocal, engine
    from app.main import app
    from app.models.document import Document
    from app.models.page import Page
    from app.models.block import Block
    from app.models.generated_feature import GeneratedFeature
    from app.services import text_generation
    from app.services.node_learning import PROMPT_REVISIONS

    settings = get_settings()
    assert settings.summary_base_url.rstrip('/') == 'https://api.groq.com/openai/v1'
    assert settings.summary_model == 'openai/gpt-oss-120b' and text_generation.configured(settings)
    assert Path(engine.url.database).resolve() == (runtime / 'smoke.db').resolve()
    Base.metadata.create_all(engine)
    cases = [
        ('photosynthesis', [
            '1.1 Quang hợp ở thực vật',
            'Quang hợp là quá trình thực vật sử dụng năng lượng ánh sáng để tổng hợp chất hữu cơ từ carbon dioxide và nước. '
            'Quá trình này diễn ra chủ yếu ở lục lạp và giải phóng oxygen.',
            'Diệp lục hấp thụ ánh sáng cần cho quang hợp. Cường độ ánh sáng, nồng độ carbon dioxide và nhiệt độ ảnh hưởng '
            'đến tốc độ quang hợp. Nhiệt độ quá cao có thể làm giảm hoạt động của enzyme tham gia quá trình này.',
        ], ['essay', 'explanation']),
        ('formula_complete', [
            '1.2 Quãng đường trong chuyển động đều',
            'Khi vật chuyển động đều với vận tốc không đổi, quãng đường được tính bằng công thức s = v × t. '
            'Trong đó s là quãng đường, đơn vị m; v là vận tốc, đơn vị m/s; t là thời gian, đơn vị s.',
            'Ví dụ: với v = 5 m/s và t = 4 s, ta có s = 5 × 4 = 20 m. Đoạn trích không trình bày cách suy ra công thức.',
        ], ['essay', 'explanation']),
        ('formula_unclear', [
            '1.3 Bản chép công thức chưa rõ',
            'Bản OCR ghi: Q = m ? ΔT. Dấu giữa m và ΔT bị mờ. Đoạn trích không giải thích Q, m, ΔT, '
            'không có đơn vị hoặc giả thiết áp dụng.',
        ], ['explanation']),
    ]
    assert sum(map(len, cases[0][1])) == 404
    report = {'provider': 'Groq', 'model': settings.summary_model, 'prompt_revisions': PROMPT_REVISIONS.copy(),
        'provider_calls': 0, 'openai_calls': 0, 'source_kind': 'synthetic_grounding_regression', 'results': []}
    current = {}
    real_client = httpx.Client
    def observe(response):
        assert response.request.url.host == 'api.groq.com'
        report['provider_calls'] += 1
        current['provider_http_status'] = response.status_code
        retry_after = response.headers.get('retry-after')
        if retry_after and retry_after.isdecimal():
            current['retry_after_seconds'] = int(retry_after)
    text_generation.httpx.Client = lambda **kw: real_client(event_hooks={'response': [observe]}, **kw)

    def save():
        (runtime/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://smoke') as client:
            for alias, texts, kinds in cases:
                with SessionLocal() as db:
                    db.add(Document(id=alias, filename=alias+'.txt', file_type='txt',
                        storage_url=str(runtime/(alias+'.txt')), status='parsed'))
                    db.flush()
                    db.add(Page(document_id=alias, page_number=1))
                    for i,text in enumerate(texts):
                        db.add(Block(id=f'{alias}-{i}',document_id=alias,page_number=1,reading_order=i,text=text,
                            block_type='heading' if i==0 else 'paragraph',heading_level=2 if i==0 else None))
                    db.commit()
                (runtime/(alias+'-sources.json')).write_text(json.dumps(texts,ensure_ascii=False,indent=2),encoding='utf-8')
                base = '/documents/'+alias
                response = await client.post(base+'/tree/build',json={}); assert response.status_code==200
                tree = response.json(); node = next(n for n in tree['nodes'] if n['node_type']=='section')
                scope = base+'/tree/nodes/'+node['id']
                tokens = {'expected_source_fingerprint':tree['source_fingerprint'],'expected_tree_fingerprint':tree['tree_fingerprint']}
                prepared = await client.post(scope+'/chunks/build',json=tokens); assert prepared.status_code==200
                payload = {**tokens,'expected_chunk_set_id':prepared.json()['set_id']}
                for kind in kinds:
                    if report['provider_calls']:
                        await asyncio.sleep(args.pause_seconds)
                    current.clear()
                    entry = {'case':alias,'kind':kind,'source_chars':sum(map(len,texts))}
                    report['results'].append(entry)
                    request = {**payload,'kind':kind,'item_count':2}
                    response = await client.post(scope+'/learning/build',json=request)
                    entry.update(current,api_status=response.status_code)
                    if response.status_code!=200:
                        entry.update(status='FAIL',application_error=response.json().get('detail'))
                        save()
                        if current.get('provider_http_status')!=200:
                            report['stopped_on_provider_error']=True
                            return
                        continue
                    data = response.json()
                    assert data['is_current'] and data['is_policy_current']
                    indexed = {f'{alias}-{i}':text for i,text in enumerate(texts)}
                    for point in data['points']:
                        for cite in point['citations']:
                            assert indexed[cite['block_id']][cite['quote_block_start']:cite['quote_block_end']]==cite['quote']
                    calls = report['provider_calls']
                    cached = await client.post(scope+'/learning/build',json=request)
                    assert cached.status_code==200 and cached.json()==data and report['provider_calls']==calls
                    history = await client.get(base+'/learning/'+data['id']); assert history.status_code==200 and history.json()==data
                    for fmt in ['json','markdown']:
                        exported = await client.get(base+'/learning/'+data['id']+'/export?format='+fmt)
                        assert exported.status_code==200
                        (runtime/f'{alias}-{kind}.{ "json" if fmt=="json" else "md"}').write_text(exported.text,encoding='utf-8')
                    entry.update(status='PASS',items=len(data['items']),exact_quotes_verified=True,cache_without_new_call=True,
                        history_and_export=True,input_tokens=data['input_tokens'],output_tokens=data['output_tokens'])
                    print(json.dumps(entry,ensure_ascii=False),flush=True)
                    save()
        with SessionLocal() as db:
            report['saved_features'] = db.scalar(select(func.count()).select_from(GeneratedFeature))
    try:
        asyncio.run(run())
    except Exception as exc:
        report['unexpected_error_type'] = type(exc).__name__
    finally:
        engine.dispose()
    report['artifact_dir'] = str(runtime.relative_to(root))
    report['independent_content_review'] = 'pending'
    save()
    print(json.dumps(report,ensure_ascii=False),flush=True)
    return 0 if len(report['results'])==5 and all(r.get('status')=='PASS' for r in report['results']) else 1


if __name__ == '__main__':
    raise SystemExit(main())

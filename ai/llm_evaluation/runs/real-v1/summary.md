# LLM batch trên tài liệu thật

- Lượt gọi: 60, thành công: 24 (40%)
- Model: openai/gpt-oss-120b
- Mục: 10 trên 5 tài liệu

| Tác vụ | Thành công | Thời gian TB (s) | Token vào TB | Token ra TB | Trích dẫn TB / kết quả |
|---|---:|---:|---:|---:|---:|
| summary | 3/10 | 7.3 | 1018 | 2086 | 6.3 |
| translation | 3/10 | 4.9 | 1167 | 1296 | 5.3 |
| multiple_choice | 3/10 | 3.8 | 1354 | 1703 | 3.0 |
| essay | 6/10 | 6.2 | 1894 | 1761 | 3.0 |
| explanation | 4/10 | 5.4 | 1764 | 1308 | 2.8 |
| flashcards | 5/10 | 5.5 | 1322 | 1220 | 3.0 |

## Lỗi

- KG_RAG_History_VietNam · 1 Introduction · summary: 502 {"detail":"API trả nội dung thiếu, bị cắt hoặc không hợp lệ. Chưa lưu kết quả."}
- KG_RAG_History_VietNam · 1 Introduction · translation: 409 {"detail":"Mục có quá nhiều phần nguồn cho một lượt dịch. Hãy chọn mục con; không cắt ngầm nội dung."}
- KG_RAG_History_VietNam · Stage 4 - Relation Extraction with three phases: · summary: 502 {"detail":"API tóm tắt chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- KG_RAG_History_VietNam · Stage 4 - Relation Extraction with three phases: · translation: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- KG_RAG_History_VietNam · Stage 4 - Relation Extraction with three phases: · multiple_choice: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- KG_RAG_History_VietNam · Stage 4 - Relation Extraction with three phases: · essay: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- KG_RAG_History_VietNam · Stage 4 - Relation Extraction with three phases: · explanation: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- KG_RAG_History_VietNam · Stage 4 - Relation Extraction with three phases: · flashcards: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- KG_RAG_History_VietNam · 6.1 Benchmark dataset · summary: 502 {"detail":"API tóm tắt chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- KG_RAG_History_VietNam · 6.1 Benchmark dataset · translation: 409 {"detail":"Mục có quá nhiều phần nguồn cho một lượt dịch. Hãy chọn mục con; không cắt ngầm nội dung."}
- KG_RAG_History_VietNam · 6.1 Benchmark dataset · multiple_choice: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- KG_RAG_History_VietNam · 6.1 Benchmark dataset · explanation: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- KG_RAG_History_VietNam · 6.1 Benchmark dataset · flashcards: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- Proposal_MultiEduKG_RAG · Tóm tắt đề xuất · summary: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- Proposal_MultiEduKG_RAG · Tóm tắt đề xuất · translation: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- Proposal_MultiEduKG_RAG · Tóm tắt đề xuất · multiple_choice: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- Proposal_MultiEduKG_RAG · Tóm tắt đề xuất · explanation: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- Proposal_MultiEduKG_RAG · 7 Thiết kế ontology ba tầng · summary: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- Proposal_MultiEduKG_RAG · 7 Thiết kế ontology ba tầng · translation: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- Proposal_MultiEduKG_RAG · 7 Thiết kế ontology ba tầng · multiple_choice: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- Proposal_MultiEduKG_RAG · 7 Thiết kế ontology ba tầng · essay: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- Proposal_MultiEduKG_RAG · 7 Thiết kế ontology ba tầng · explanation: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- Proposal_MultiEduKG_RAG · 7 Thiết kế ontology ba tầng · flashcards: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- Proposal_MultiEduKG_RAG · 12.2 Chỉ số đánh giá · summary: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- Proposal_MultiEduKG_RAG · 12.2 Chỉ số đánh giá · multiple_choice: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- Proposal_MultiEduKG_RAG · 12.2 Chỉ số đánh giá · essay: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- You_Only_Live_Once · Abstract · translation: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- You_Only_Live_Once · Abstract · multiple_choice: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- You_Only_Live_Once · Abstract · explanation: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- You_Only_Live_Once · Abstract · flashcards: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- You_Only_Live_Once · 6.1 Experimental Setup · summary: 502 {"detail":"API tóm tắt chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- You_Only_Live_Once · 6.1 Experimental Setup · translation: 502 {"detail":"API AI chưa trả kết quả. Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- You_Only_Live_Once · 6.1 Experimental Setup · multiple_choice: 409 {"detail":"Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả."}
- You_Only_Live_Once · 6.1 Experimental Setup · essay: 502 {"detail":"API AI chưa trả kết quả (HTTP 400, json_validate_failed). Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- You_Only_Live_Once · 6.1 Experimental Setup · explanation: 502 {"detail":"API AI chưa trả kết quả (HTTP 400, json_validate_failed). Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}
- You_Only_Live_Once · 6.1 Experimental Setup · flashcards: 502 {"detail":"API AI chưa trả kết quả (HTTP 400, json_validate_failed). Kiểm tra cấu hình hoặc hạn mức rồi thử lại."}

Lượt trả về kết quả đã lưu (không gọi model) có thời gian rất ngắn; xem `results.jsonl`.
Chấm tay trong `rubric.csv`: bám nguồn, đúng, hữu ích theo thang 1–5.

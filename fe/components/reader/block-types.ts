export function formatBlockType(type: string): string {
  const labels: Record<string, string> = {
    title: "Tiêu đề tài liệu", heading: "Tiêu đề mục", paragraph: "Đoạn văn",
    doc_title: "Tiêu đề tài liệu", paragraph_title: "Tiêu đề mục", text: "Đoạn văn",
    list: "Danh sách", image: "Hình ảnh", table: "Bảng", equation: "Công thức",
    caption: "Chú thích", page_number: "Số trang", header: "Đầu trang", footer: "Chân trang",
    footnote: "Chú thích cuối trang", reference: "Tài liệu tham khảo", unknown: "Chưa phân loại",
  };
  return labels[type] ?? type.replaceAll("_", " ");
}

// Synthetic document for the prototype only: a photosynthesis lesson with its content tree.
window.MAP_DATA = {
  title: "Quang hợp ở thực vật.pdf",
  tree: [
    { id: "root", parent: null, level: 0, title: "Quang hợp ở thực vật", pages: [1, 13], blocks: 48 },
    { id: "c1", parent: "root", level: 1, title: "Chương I. Khái quát quang hợp", pages: [1, 3], blocks: 11 },
    { id: "s11", parent: "c1", level: 2, title: "1.1 Khái niệm quang hợp", pages: [1, 1], blocks: 3, results: [
      { id: "r-s11-exp", kind: "Giải thích", title: "Quang hợp là gì?", points: ["Thực vật dùng năng lượng ánh sáng để tổng hợp chất hữu cơ từ CO₂ và nước.", "Quá trình diễn ra chủ yếu ở lục lạp của tế bào lá."] } ] },
    { id: "s12", parent: "c1", level: 2, title: "1.2 Vai trò của quang hợp", pages: [2, 2], blocks: 4 },
    { id: "s13", parent: "c1", level: 2, title: "1.3 Lục lạp — bào quan quang hợp", pages: [3, 3], blocks: 4 },
    { id: "c2", parent: "root", level: 1, title: "Chương II. Cơ chế quang hợp", pages: [4, 9], blocks: 21 },
    { id: "s21", parent: "c2", level: 2, title: "2.1 Pha sáng", pages: [4, 5], blocks: 8, results: [
      { id: "r-s21-sum", kind: "Tóm tắt", title: "Tóm tắt · 2.1 Pha sáng", points: ["Diễn ra ở màng thylakoid, cần ánh sáng.", "Quang phân li nước giải phóng O₂.", "Tạo ATP và NADPH cho pha tối."] },
      { id: "r-s21-fc", kind: "Flashcards", title: "3 thẻ · 2.1 Pha sáng", points: ["Pha sáng diễn ra ở đâu? → Màng thylakoid.", "Sản phẩm của pha sáng? → ATP, NADPH, O₂.", "O₂ sinh ra từ đâu? → Quang phân li nước."] } ] },
    { id: "s211", parent: "s21", level: 3, title: "2.1.1 Hấp thụ ánh sáng", pages: [4, 4], blocks: 4 },
    { id: "s212", parent: "s21", level: 3, title: "2.1.2 Quang phân li nước", pages: [5, 5], blocks: 4 },
    { id: "s22", parent: "c2", level: 2, title: "2.2 Pha tối — chu trình Calvin", pages: [6, 7], blocks: 7 },
    { id: "s23", parent: "c2", level: 2, title: "2.3 Quang hợp ở thực vật C4 và CAM", pages: [8, 9], blocks: 6 },
    { id: "c3", parent: "root", level: 1, title: "Chương III. Các nhân tố ảnh hưởng", pages: [10, 12], blocks: 12 },
    { id: "s31", parent: "c3", level: 2, title: "3.1 Ánh sáng", pages: [10, 10], blocks: 4 },
    { id: "s32", parent: "c3", level: 2, title: "3.2 Nồng độ CO₂", pages: [11, 11], blocks: 4 },
    { id: "s33", parent: "c3", level: 2, title: "3.3 Nhiệt độ và nước", pages: [12, 12], blocks: 4 },
    { id: "c4", parent: "root", level: 1, title: "Chương IV. Ứng dụng", pages: [13, 13], blocks: 4 },
    { id: "s41", parent: "c4", level: 2, title: "4.1 Tăng năng suất cây trồng", pages: [13, 13], blocks: 4 },
  ],
  // "Mô phỏng: cây đổi" — what an edited/rebuilt tree looks like to the map.
  treeEdit: {
    rename: { s22: "2.2 Chu trình Calvin (pha tối)" },
    add: [{ id: "s24", parent: "c2", level: 2, title: "2.4 Hô hấp sáng", pages: [9, 9], blocks: 3 }],
  },
};

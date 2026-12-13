/* Synthetic demo document for the block AI popover prototype. No API data, OCR output or user documents. */
window.BlockPopoverData = (() => {
  const blocks = [
    { id: 'b1', page: 1, type: 'heading', node: 'n1', text: '1. Khái niệm quang hợp' },
    { id: 'b2', page: 1, type: 'paragraph', node: 'n1', text: 'Quang hợp là quá trình thực vật sử dụng năng lượng ánh sáng để tổng hợp chất hữu cơ từ carbon dioxide và nước. Quá trình này diễn ra chủ yếu ở lục lạp và giải phóng oxygen vào khí quyển, cung cấp nguồn oxygen cho hầu hết sinh vật.' },
    { id: 'b3', page: 1, type: 'paragraph', node: 'n1', text: 'Sắc tố diệp lục hấp thụ mạnh ánh sáng đỏ và xanh tím, phản xạ ánh sáng xanh lục nên lá cây có màu xanh.' },
    { id: 'b4', page: 1, type: 'figure', node: 'n1', text: '', caption: 'b5' },
    { id: 'b5', page: 1, type: 'caption', node: 'n1', text: 'Hình 1. Cấu trúc lục lạp: màng thylakoid xếp thành grana nằm trong chất nền (stroma).' },
    { id: 'b6', page: 2, type: 'heading', node: 'n2', text: '2.1. Pha sáng' },
    { id: 'b7', page: 2, type: 'paragraph', node: 'n2', text: 'Pha sáng diễn ra ở màng thylakoid. Năng lượng ánh sáng được dùng để phân li nước, giải phóng oxygen và tạo ATP, NADPH. Hai sản phẩm này được chuyển sang chất nền để dùng cho pha tối.' },
    { id: 'b8', page: 2, type: 'equation', node: 'n2', text: '6CO₂ + 6H₂O → C₆H₁₂O₆ + 6O₂ (ánh sáng, diệp lục)' },
    { id: 'b9', page: 2, type: 'paragraph', node: 'n2', text: 'Cường độ ánh sáng, nồng độ CO₂ và nhiệt độ ảnh hưởng đến tốc độ quang hợp. Khi nhiệt độ quá cao, hoạt động của enzyme tham gia quá trình này giảm.' },
  ];

  const nodes = {
    n1: { id: 'n1', title: '1. Khái niệm quang hợp', pages: 'Tr.1' },
    n2: { id: 'n2', title: '2.1. Pha sáng', pages: 'Tr.2' },
  };

  /* Canned, source-bound results. Each point cites block ids; the prototype never generates text. */
  const results = {
    explanation: {
      b2: [{ text: 'Quang hợp là cách thực vật dùng năng lượng ánh sáng để tạo chất hữu cơ từ CO₂ và nước.', cite: ['b2'] },
           { text: 'Nơi diễn ra chủ yếu là lục lạp; sản phẩm phụ là oxygen thải vào khí quyển.', cite: ['b2'] }],
      b3: [{ text: 'Diệp lục hấp thụ mạnh ánh sáng đỏ và xanh tím.', cite: ['b3'] },
           { text: 'Ánh sáng xanh lục bị phản xạ lại, vì vậy mắt ta thấy lá có màu xanh.', cite: ['b3'] }],
      b5: [{ text: 'Chú thích mô tả lục lạp gồm các màng thylakoid xếp chồng thành grana.', cite: ['b5'] },
           { text: 'Các grana nằm trong chất nền gọi là stroma.', cite: ['b5'] }],
      b7: [{ text: 'Pha sáng xảy ra ở màng thylakoid và cần năng lượng ánh sáng.', cite: ['b7'] },
           { text: 'Ánh sáng dùng để phân li nước: tạo ra oxygen, ATP và NADPH.', cite: ['b7'] },
           { text: 'ATP và NADPH được chuyển sang chất nền để dùng ở pha tối.', cite: ['b7'] }],
      b8: [{ text: 'Phương trình tổng quát: 6 phân tử CO₂ và 6 phân tử H₂O tạo 1 phân tử glucose (C₆H₁₂O₆) và 6 phân tử O₂.', cite: ['b8'] },
           { text: 'Điều kiện ghi trong ngoặc: cần ánh sáng và diệp lục. Nguồn không nêu các bước trung gian.', cite: ['b8'] }],
      b9: [{ text: 'Ba yếu tố ảnh hưởng đến tốc độ quang hợp: cường độ ánh sáng, nồng độ CO₂ và nhiệt độ.', cite: ['b9'] },
           { text: 'Nhiệt độ quá cao làm enzyme hoạt động kém đi. Nguồn không nêu ngưỡng nhiệt độ cụ thể.', cite: ['b9'] }],
    },
    translation: {
      b1: [{ text: '1. The concept of photosynthesis', cite: ['b1'] }],
      b2: [{ text: 'Photosynthesis is the process by which plants use light energy to synthesise organic matter from carbon dioxide and water. It takes place mainly in chloroplasts and releases oxygen into the atmosphere, supplying oxygen to most living organisms.', cite: ['b2'] }],
      b3: [{ text: 'Chlorophyll strongly absorbs red and blue-violet light and reflects green light, which is why leaves look green.', cite: ['b3'] }],
      b5: [{ text: 'Figure 1. Chloroplast structure: thylakoid membranes stacked into grana within the stroma.', cite: ['b5'] }],
      b6: [{ text: '2.1. The light-dependent stage', cite: ['b6'] }],
      b7: [{ text: 'The light-dependent stage takes place in the thylakoid membrane. Light energy splits water, releasing oxygen and producing ATP and NADPH. Both products move to the stroma for use in the dark stage.', cite: ['b7'] }],
      b8: [{ text: '6CO₂ + 6H₂O → C₆H₁₂O₆ + 6O₂ (light, chlorophyll)', cite: ['b8'] }],
      b9: [{ text: 'Light intensity, CO₂ concentration and temperature affect the rate of photosynthesis. At excessive temperatures, the enzymes involved become less active.', cite: ['b9'] }],
    },
    summary: {
      multi: [{ text: 'Quang hợp dùng năng lượng ánh sáng để tạo chất hữu cơ từ CO₂ và nước, diễn ra chủ yếu ở lục lạp.', cite: ['b2'] },
              { text: 'Pha sáng ở màng thylakoid phân li nước, tạo oxygen, ATP và NADPH cho pha tối.', cite: ['b7'] },
              { text: 'Tốc độ quang hợp phụ thuộc ánh sáng, CO₂ và nhiệt độ.', cite: ['b9'] }],
      b2: [{ text: 'Quang hợp tạo chất hữu cơ từ CO₂ và nước nhờ ánh sáng, chủ yếu ở lục lạp, và giải phóng oxygen.', cite: ['b2'] }],
      b7: [{ text: 'Pha sáng ở thylakoid dùng ánh sáng phân li nước, tạo O₂, ATP và NADPH cho pha tối.', cite: ['b7'] }],
    },
  };

  return { title: 'Sinh học 10 · Bài 8 Quang hợp.pdf', blocks, nodes, results };
})();

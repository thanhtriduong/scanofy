/* Synthetic, immutable demo document. No API data, OCR output or user documents. */
window.ScanofyV3Data = (() => {
  const document = {
    id: 'demo-bio10-ch3',
    title: 'Sinh học 10 · Chương 3 Chuyển hóa năng lượng.pdf',
    snapshot: 'demo-v3-snapshot-1',
    engine: 'MinerU 4.2.3',
    route: 'PDF có lớp chữ → MinerU',
    gate: 'Đạt',
    pages: 3,
  };

  const blocks = [
    { id: 'b1', page: 1, type: 'heading', text: 'Chương 3. Chuyển hóa năng lượng trong tế bào' },
    { id: 'b2', page: 1, type: 'heading', text: 'Bài 8. Quang hợp' },
    { id: 'b3', page: 1, type: 'heading', text: '1. Khái niệm quang hợp' },
    { id: 'b4', page: 1, type: 'paragraph', text: 'Quang hợp là quá trình thực vật sử dụng năng lượng ánh sáng để tổng hợp chất hữu cơ từ carbon dioxide và nước. Quá trình này diễn ra chủ yếu ở lục lạp và giải phóng oxygen.',
      en: 'Photosynthesis is the process by which plants use light energy to synthesise organic matter from carbon dioxide and water. It takes place mainly in chloroplasts and releases oxygen.' },
    { id: 'b5', page: 1, type: 'paragraph', text: 'Sắc tố diệp lục trong lục lạp hấp thụ ánh sáng đỏ và xanh tím mạnh nhất, phản xạ ánh sáng xanh lục nên lá cây có màu xanh.',
      en: 'Chlorophyll pigments in chloroplasts absorb red and blue-violet light most strongly and reflect green light, which is why leaves look green.' },
    { id: 'b6', page: 2, type: 'heading', text: '2. Các pha của quang hợp' },
    { id: 'b7', page: 2, type: 'heading', text: '2.1. Pha sáng' },
    { id: 'b8', page: 2, type: 'paragraph', text: 'Pha sáng diễn ra ở màng thylakoid. Năng lượng ánh sáng được dùng để phân li nước, giải phóng oxygen và tạo ATP, NADPH cho pha tối.',
      en: 'The light-dependent stage takes place in the thylakoid membrane. Light energy splits water, releases oxygen and produces ATP and NADPH for the dark stage.' },
    { id: 'b9', page: 2, type: 'equation', text: '6CO₂ + 6H₂O → C₆H₁₂O₆ + 6O₂ (ánh sáng, diệp lục)',
      en: '6CO₂ + 6H₂O → C₆H₁₂O₆ + 6O₂ (light, chlorophyll)' },
    { id: 'b10', page: 2, type: 'heading', text: '2.2. Pha tối' },
    { id: 'b11', page: 2, type: 'paragraph', text: 'Pha tối diễn ra ở chất nền lục lạp. ATP và NADPH từ pha sáng được dùng để cố định CO₂ thành đường qua chu trình Calvin.',
      en: 'The dark stage takes place in the chloroplast stroma. ATP and NADPH from the light stage are used to fix CO₂ into sugar through the Calvin cycle.' },
    { id: 'b12', page: 3, type: 'heading', text: '3. Các yếu tố ảnh hưởng đến quang hợp' },
    { id: 'b13', page: 3, type: 'paragraph', text: 'Cường độ ánh sáng, nồng độ CO₂ và nhiệt độ ảnh hưởng đến tốc độ quang hợp. Nhiệt độ quá cao làm giảm hoạt động của enzyme tham gia quá trình này.',
      en: 'Light intensity, CO₂ concentration and temperature affect the rate of photosynthesis. Excessive temperature reduces the activity of the enzymes involved.' },
    { id: 'b14', page: 3, type: 'table', text: 'Ánh sáng: tăng cường độ làm tăng tốc độ đến điểm bão hòa · CO₂: tăng nồng độ làm tăng tốc độ đến ngưỡng · Nhiệt độ: tối ưu khoảng 25–35 °C',
      rows: [['Yếu tố', 'Ảnh hưởng'], ['Ánh sáng', 'Tăng cường độ làm tăng tốc độ đến điểm bão hòa'], ['CO₂', 'Tăng nồng độ làm tăng tốc độ đến ngưỡng'], ['Nhiệt độ', 'Tối ưu khoảng 25–35 °C']],
      en: 'Light: higher intensity raises the rate up to saturation · CO₂: higher concentration raises the rate up to a threshold · Temperature: optimum around 25–35 °C' },
    { id: 'b15', page: 3, type: 'heading', text: 'Bài 9. Hô hấp tế bào' },
    { id: 'b16', page: 3, type: 'heading', text: '1. Khái niệm hô hấp tế bào' },
    { id: 'b17', page: 3, type: 'paragraph', text: 'Hô hấp tế bào là quá trình phân giải chất hữu cơ thành CO₂ và nước, đồng thời giải phóng năng lượng tích lũy trong ATP. Quá trình này diễn ra chủ yếu ở ti thể.',
      en: 'Cellular respiration breaks organic matter down into CO₂ and water while releasing energy stored as ATP. It takes place mainly in mitochondria.' },
  ];

  // Tree built by the (simulated) hierarchy builder: every node points at source blocks.
  const nodes = [
    { id: 'n-ch3', parent: null, level: 1, title: 'Chương 3. Chuyển hóa năng lượng', heading: 'b1', blocks: [] },
    { id: 'n-b8', parent: 'n-ch3', level: 2, title: 'Bài 8. Quang hợp', heading: 'b2', blocks: [] },
    { id: 'n-b8-1', parent: 'n-b8', level: 3, title: '1. Khái niệm quang hợp', heading: 'b3', blocks: ['b4', 'b5'] },
    { id: 'n-b8-2', parent: 'n-b8', level: 3, title: '2. Các pha của quang hợp', heading: 'b6', blocks: [] },
    { id: 'n-b8-21', parent: 'n-b8-2', level: 4, title: '2.1. Pha sáng', heading: 'b7', blocks: ['b8', 'b9'] },
    { id: 'n-b8-22', parent: 'n-b8-2', level: 4, title: '2.2. Pha tối', heading: 'b10', blocks: ['b11'] },
    { id: 'n-b8-3', parent: 'n-b8', level: 3, title: '3. Các yếu tố ảnh hưởng', heading: 'b12', blocks: ['b13', 'b14'] },
    { id: 'n-b9', parent: 'n-ch3', level: 2, title: 'Bài 9. Hô hấp tế bào', heading: 'b15', blocks: [] },
    { id: 'n-b9-1', parent: 'n-b9', level: 3, title: '1. Khái niệm hô hấp tế bào', heading: 'b16', blocks: ['b17'] },
  ];

  const blockIndex = Object.fromEntries(blocks.map(b => [b.id, b]));
  const nodeIndex = Object.fromEntries(nodes.map(n => [n.id, n]));
  const children = id => nodes.filter(n => n.parent === id);
  const descendantBlocks = id => [...nodeIndex[id].blocks, ...children(id).flatMap(c => descendantBlocks(c.id))];
  const contentBlocks = id => descendantBlocks(id).filter(b => blockIndex[b].type !== 'heading');
  const leafOf = blockId => nodes.find(n => n.blocks.includes(blockId)) || null;
  const pagesOf = ids => {
    const pages = ids.map(id => blockIndex[id].page);
    return pages.length ? [Math.min(...pages), Math.max(...pages)] : [1, 1];
  };

  const distractors = [
    'Quá trình chỉ diễn ra vào ban đêm ở rễ cây.',
    'Năng lượng được lấy hoàn toàn từ chất khoáng trong đất.',
    'Sản phẩm chính của quá trình là khí nitrogen.',
    'Quá trình không cần đến bất kỳ sắc tố nào.',
    'Quá trình diễn ra chủ yếu trong nhân tế bào.',
  ];

  Object.values(blockIndex).forEach(Object.freeze);
  Object.values(nodeIndex).forEach(Object.freeze);
  return Object.freeze({ document, blocks, nodes, blockIndex, nodeIndex, children, descendantBlocks, contentBlocks, leafOf, pagesOf, distractors });
})();

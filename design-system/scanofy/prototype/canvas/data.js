/* Synthetic, immutable source registry. No API data or user documents. */
window.ScanofyCanvasDemo = (() => {
  const documents = {
    biology:{id:'biology',title:'Sinh học thực vật.pdf',snapshot:'demo-biology-v1',heading:'Quang hợp ở thực vật',pages:{1:['bio-definition','bio-chlorophyll'],2:['bio-factors','bio-temperature']}},
    algebra:{id:'algebra',title:'Đại số cơ bản.pdf',snapshot:'demo-algebra-v1',heading:'Hàm số bậc nhất',pages:{1:['math-function','math-graph'],2:['math-example']}},
  };
  const sources = {
    'bio-definition':{doc:'biology',page:1,block:'b1',title:'Quang hợp là gì?',section:'1.1 Quang hợp',text:'Quang hợp là quá trình thực vật sử dụng năng lượng ánh sáng để tổng hợp chất hữu cơ từ carbon dioxide và nước. Quá trình này diễn ra chủ yếu ở lục lạp và giải phóng oxygen.'},
    'bio-chlorophyll':{doc:'biology',page:1,block:'b2',title:'Vai trò của diệp lục',section:'1.1 Quang hợp',text:'Diệp lục hấp thụ ánh sáng cần cho quang hợp.'},
    'bio-factors':{doc:'biology',page:2,block:'b3',title:'Các yếu tố ảnh hưởng',section:'1.2 Các yếu tố ảnh hưởng',text:'Cường độ ánh sáng, nồng độ carbon dioxide và nhiệt độ ảnh hưởng đến tốc độ quang hợp.'},
    'bio-temperature':{doc:'biology',page:2,block:'b4',title:'Nhiệt độ quá cao',section:'1.2 Các yếu tố ảnh hưởng',text:'Nhiệt độ quá cao có thể làm giảm hoạt động của enzyme tham gia quá trình này.'},
    'math-function':{doc:'algebra',page:1,block:'a1',title:'Dạng hàm số bậc nhất',section:'1. Hàm số bậc nhất',text:'Hàm số bậc nhất có dạng y = ax + b, trong đó a và b là các hằng số và a khác 0.'},
    'math-graph':{doc:'algebra',page:1,block:'a2',title:'Đồ thị hàm số',section:'1. Hàm số bậc nhất',text:'Đồ thị của hàm số bậc nhất là một đường thẳng.'},
    'math-example':{doc:'algebra',page:2,block:'a3',title:'Ví dụ y = 2x + 1',section:'2. Ví dụ',text:'Với hàm số y = 2x + 1: khi x = 0 thì y = 1; khi x = 1 thì y = 3.'},
  };
  for(const [id,source] of Object.entries(sources))Object.freeze(Object.assign(source,{id,snapshot:documents[source.doc].snapshot}));
  const resultRefs=['ai:summary:bio-definition,bio-chlorophyll','ai:explanation:bio-factors,bio-temperature','ai:summary:math-function,math-graph'];
  function resolve(ref){
    if(typeof ref!=='string'||ref.length>300)return null;
    if(Object.hasOwn(sources,ref))return {ref,type:'excerpt',title:sources[ref].title,paragraphs:[sources[ref].text],sources:[ref],doc:sources[ref].doc};
    const match=/^ai:(summary|explanation):([a-z,-]+)$/.exec(ref);if(!match)return null;
    const ids=match[2].split(',');if(ids.length<1||ids.length>4||new Set(ids).size!==ids.length||!ids.every(id=>Object.hasOwn(sources,id)))return null;
    const src=ids.map(id=>sources[id]);if(src.some(s=>s.doc!==src[0].doc))return null;
    return {ref,type:'result',kind:match[1],title:(match[1]==='summary'?'Tóm tắt':'Giải thích')+' · '+src[0].section,paragraphs:src.map(s=>s.text),sources:ids,doc:src[0].doc};
  }
  const initialItems=()=>[
    {id:'card-1',ref:'bio-definition',x:60,y:70,collapsed:false},
    {id:'card-2',ref:'bio-chlorophyll',x:75,y:405,collapsed:false},
    {id:'card-3',ref:resultRefs[0],x:520,y:170,collapsed:false},
  ];
  return {registryVersion:'scanofy-demo-sources-20261211-v1',documents:Object.freeze(documents),sources:Object.freeze(sources),resultRefs,resolve,initialItems};
})();

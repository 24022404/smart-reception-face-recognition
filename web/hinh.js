// Hình vẽ tự tạo: hình minh họa khi chưa có dữ liệu
const svgNet = than => `<svg viewBox="0 0 190 110" fill="none" stroke="#0e7490" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><ellipse cx="95" cy="101" rx="86" ry="6" fill="#0e8fb0" fill-opacity=".12" stroke="none"/>${than}</svg>`;
const HINH_TRONG = {
  ve: svgNet('<path d="M38 24H152V45a10 10 0 000 20V90H38V65a10 10 0 000-20Z" fill="#fff"/><path d="M112 24V90" stroke-dasharray="4 5"/><path d="M52 40h16v16H52zM76 40h16v16H76zM52 64h16v16H52zM77 65h5v5h-5zM87 75h5v5h-5zM77 75h5M87 65h5" fill="#0e8fb0" fill-opacity=".2"/><circle cx="132" cy="48" r="8" fill="#12a583" fill-opacity=".25"/><path d="M120 76c0-18 24-18 24 0"/>'),
  nguoi: svgNet('<rect x="40" y="22" width="110" height="70" fill="#fff"/><path d="M82 22V12h26v10"/><circle cx="68" cy="50" r="11" fill="#12a583" fill-opacity=".25"/><path d="M50 80c0-24 36-24 36 0M100 44h36M100 58h36M100 72h22"/>'),
  vao: svgNet('<path d="M40 96V30h16v66M134 96V30h16v66" fill="#0e8fb0" fill-opacity=".13"/><path d="M56 40h78M56 62h26M108 62h26M64 62v34M74 62v34M116 62v34M126 62v34M30 96h130"/><circle cx="95" cy="62" r="7" fill="#12a583" fill-opacity=".25"/><path d="M84 96c0-28 22-28 22 0"/>'),
  viec: svgNet('<path d="M95 12l40 15v26c0 22-17 36-40 44-23-8-40-22-40-44V27Z" fill="#fff"/><path d="M76 53l13 13 26-27" stroke="#157347" stroke-width="4"/>'),
};
const trongRong = (hinh, ten, mota, nut = '') => `<div class="trong_rong">${HINH_TRONG[hinh]}<h2>${ten}</h2><p>${mota}</p>${nut}</div>`;


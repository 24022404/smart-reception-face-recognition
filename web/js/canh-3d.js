// Cảnh 3D cổng văn phòng: người đi tới, camera nhận ra, cửa kính tự mở, lời chào hiện trên cửa.
import * as THREE from '../vendor/three/three.module.min.js';

const CHU_KY = 12;              // giây cho một lượt đi qua cổng
const MAU_AO = [0x1b62c0, 0x12704f, 0x8a4b00, 0x44597a];

function buoiTrongNgay() {
  const g = new Date().getHours();
  if (g >= 4 && g < 11) return 'buổi sáng';
  if (g >= 11 && g < 13) return 'buổi trưa';
  if (g >= 13 && g < 18) return 'buổi chiều';
  return 'buổi tối';
}

function vatLieu(mau, them = {}) {
  return new THREE.MeshStandardMaterial({ color: mau, roughness: 0.8, metalness: 0.0, ...them });
}

function dat(vat, x, y, z) {
  vat.position.set(x, y, z);
  return vat;
}

function hop(w, h, d, vl) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), vl);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
}

function taoBienChu(chuChinh, chuPhu) {
  const c = document.createElement('canvas');
  c.width = 640;
  c.height = 200;
  const g = c.getContext('2d');
  g.fillStyle = '#ffffff';
  g.strokeStyle = '#12a06e';
  g.lineWidth = 8;
  g.beginPath();
  g.roundRect(8, 8, 624, 184, 36);
  g.fill();
  g.stroke();
  g.fillStyle = '#0f2540';
  g.textAlign = 'center';
  g.font = '700 64px "Be Vietnam Pro", system-ui, sans-serif';
  g.fillText(chuChinh, 320, 98);
  g.fillStyle = '#44597a';
  g.font = '500 36px "Be Vietnam Pro", system-ui, sans-serif';
  g.fillText(chuPhu, 320, 152);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

function taoBang(chu) {
  const c = document.createElement('canvas');
  c.width = 1024;
  c.height = 128;
  const g = c.getContext('2d');
  g.fillStyle = '#1b62c0';
  g.fillRect(0, 0, 1024, 128);
  g.fillStyle = '#ffffff';
  g.textAlign = 'center';
  g.font = '600 60px "Be Vietnam Pro", system-ui, sans-serif';
  g.fillText(chu, 512, 84);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export async function khoiTaoCanh(canvas, { khiCham } = {}) {
  try { await document.fonts.load('700 64px "Be Vietnam Pro"'); } catch (e) { /* dùng phông dự phòng */ }

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'low-power' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.setClearColor(0xeaf3fc, 1);

  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0xeaf3fc, 22, 40);
  const cam = new THREE.PerspectiveCamera(38, 4 / 3, 0.1, 60);
  cam.position.set(6.2, 4.4, 11);
  cam.lookAt(0, 2.0, 0);

  scene.add(new THREE.HemisphereLight(0xffffff, 0xc9dcf0, 1.6));
  const mat = new THREE.DirectionalLight(0xffffff, 1.6);
  mat.position.set(5, 9, 6);
  mat.castShadow = true;
  mat.shadow.mapSize.set(1024, 1024);
  Object.assign(mat.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8 });
  scene.add(mat);

  // nền và lối đi
  const nen = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), vatLieu(0xdfe8f2));
  nen.rotation.x = -Math.PI / 2;
  nen.receiveShadow = true;
  scene.add(nen);
  const loi = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 14), vatLieu(0xf3f7fb));
  loi.rotation.x = -Math.PI / 2;
  loi.position.set(0, 0.01, 6);
  loi.receiveShadow = true;
  scene.add(loi);

  // mặt tiền văn phòng có ô cửa ở giữa
  const tuong = vatLieu(0xffffff);
  const cao = 4.2;
  scene.add(dat(hop(4.2, cao, 0.4, tuong), -3.4, cao / 2, 0));
  scene.add(dat(hop(4.2, cao, 0.4, tuong), 3.4, cao / 2, 0));
  scene.add(dat(hop(2.6, cao - 2.8, 0.4, tuong), 0, 2.8 + (cao - 2.8) / 2, 0));
  const bang = new THREE.Mesh(new THREE.PlaneGeometry(4.4, 0.55), new THREE.MeshBasicMaterial({ map: taoBang('FaceGreet · Văn phòng') }));
  bang.position.set(0, 3.6, 0.21);
  scene.add(bang);
  for (const x of [-3.6, 3.6]) {
    const cuaSo = hop(1.6, 1.1, 0.05, vatLieu(0xcfe3f8, { roughness: 0.2 }));
    cuaSo.position.set(x, 2.4, 0.21);
    scene.add(cuaSo);
  }
  const khungCua = vatLieu(0x144d99);
  scene.add(dat(hop(0.08, 2.8, 0.5, khungCua), -1.3, 1.4, 0));
  scene.add(dat(hop(0.08, 2.8, 0.5, khungCua), 1.3, 1.4, 0));

  // hai cánh cửa kính trượt
  const kinh = new THREE.MeshStandardMaterial({ color: 0x9cc8f0, roughness: 0.1, metalness: 0.1, transparent: true, opacity: 0.45 });
  const canhTrai = hop(1.26, 2.72, 0.06, kinh);
  const canhPhai = hop(1.26, 2.72, 0.06, kinh);
  canhTrai.castShadow = false;
  canhPhai.castShadow = false;
  canhTrai.position.set(-0.64, 1.36, 0.05);
  canhPhai.position.set(0.64, 1.36, 0.05);
  scene.add(canhTrai, canhPhai);

  // cột camera
  const cot = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 1.9, 16), vatLieu(0x44597a));
  cot.position.set(1.9, 0.95, 0.9);
  cot.castShadow = true;
  scene.add(cot);
  const thanCam = hop(0.34, 0.22, 0.3, vatLieu(0x0f2540));
  thanCam.position.set(1.9, 2.0, 0.9);
  scene.add(thanCam);
  const den = new THREE.Mesh(new THREE.SphereGeometry(0.045, 16, 16), new THREE.MeshStandardMaterial({ color: 0x4d9cf0, emissive: 0x4d9cf0, emissiveIntensity: 1 }));
  den.position.set(1.9, 2.0, 1.06);
  scene.add(den);

  // người đi tới
  const nguoi = new THREE.Group();
  const ao = vatLieu(MAU_AO[0]);
  const than = new THREE.Mesh(new THREE.CapsuleGeometry(0.3, 0.8, 6, 16), ao);
  than.position.y = 0.85;
  than.castShadow = true;
  const dau = new THREE.Mesh(new THREE.SphereGeometry(0.21, 24, 24), vatLieu(0xf1c9a5));
  dau.position.y = 1.62;
  dau.castShadow = true;
  nguoi.add(than, dau);
  const khungMat = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(0.56, 0.6, 0.02)),
    new THREE.LineBasicMaterial({ color: 0x12a06e }));
  khungMat.position.set(0, 1.64, 0.28);
  khungMat.visible = false;
  nguoi.add(khungMat);
  scene.add(nguoi);

  // bảng lời chào
  const gio = () => new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
  const loiChao = new THREE.Sprite(new THREE.SpriteMaterial({ map: taoBienChu(`Chào ${buoiTrongNgay()}!`, `Đã ghi giờ đến ${gio()}`), transparent: true, opacity: 0 }));
  loiChao.scale.set(2.6, 0.81, 1);
  loiChao.position.set(0, 4.75, 1.4);
  scene.add(loiChao);

  // kích thước theo khung chứa
  const doiCo = () => {
    const r = canvas.getBoundingClientRect();
    if (!r.width || !r.height) return;
    renderer.setSize(r.width, r.height, false);
    cam.aspect = r.width / r.height;
    cam.updateProjectionMatrix();
  };
  const quanSatCo = new ResizeObserver(doiCo);
  quanSatCo.observe(canvas);
  doiCo();

  let tamDung = false;
  let dungHan = false;
  let thoiGian = 0;
  let truoc = performance.now();
  let luot = 0;
  const doFps = { batDau: performance.now(), khung: 0, daKiem: false };

  function capNhat(t) {
    const k = (t % CHU_KY) / CHU_KY;
    const luotMoi = Math.floor(t / CHU_KY);
    if (luotMoi !== luot) {
      luot = luotMoi;
      ao.color.setHex(MAU_AO[luot % MAU_AO.length]);
      loiChao.material.map.dispose();
      loiChao.material.map = taoBienChu(`Chào ${buoiTrongNgay()}!`, `Đã ghi giờ đến ${gio()}`);
    }
    // 0-0.4: đi từ xa tới trước cửa; 0.4-0.55: dừng, được nhận ra; 0.55-0.85: đi qua cửa; 0.85-1: khuất
    let z;
    if (k < 0.4) z = 9 - (k / 0.4) * 7.2;
    else if (k < 0.55) z = 1.8;
    else if (k < 0.85) z = 1.8 - ((k - 0.55) / 0.3) * 4.6;
    else z = -2.8;
    const dangDi = k < 0.4 || (k > 0.55 && k < 0.85);
    nguoi.position.set(0, dangDi ? Math.abs(Math.sin(t * 9)) * 0.05 : 0, z);
    nguoi.visible = k < 0.85;
    const nhanRa = k > 0.36 && k < 0.7;
    khungMat.visible = k > 0.38 && k < 0.55;
    den.material.color.setHex(nhanRa ? 0x3ddc97 : 0x4d9cf0);
    den.material.emissive.setHex(nhanRa ? 0x3ddc97 : 0x4d9cf0);
    const mo = k > 0.46 && k < 0.88 ? Math.min(1, (k - 0.46) / 0.06, (0.88 - k) / 0.06) : 0;
    canhTrai.position.x = -0.64 - mo * 1.2;
    canhPhai.position.x = 0.64 + mo * 1.2;
    const hien = k > 0.4 && k < 0.78 ? Math.min(1, (k - 0.4) / 0.04, (0.78 - k) / 0.05) : 0;
    loiChao.material.opacity = hien;
    loiChao.position.y = 4.65 + hien * 0.1;
  }

  function khung(bay) {
    if (dungHan) return;
    const dt = Math.min(0.1, (bay - truoc) / 1000);
    truoc = bay;
    if (!tamDung) {
      thoiGian += dt;
      capNhat(thoiGian);
      renderer.render(scene, cam);
      // tự kiểm tốc độ trong 3 giây đầu: dưới 20 khung/giây thì về ảnh tĩnh
      if (!doFps.daKiem) {
        doFps.khung += 1;
        const troi = (bay - doFps.batDau) / 1000;
        if (troi > 3) {
          doFps.daKiem = true;
          if (doFps.khung / troi < 20 && khiCham) { khiCham(); return; }
        }
      }
    }
    requestAnimationFrame(khung);
  }
  capNhat(0);
  renderer.render(scene, cam);
  requestAnimationFrame(khung);

  return {
    tamDung(co) {
      tamDung = co;
      if (!co) { truoc = performance.now(); doFps.batDau = performance.now(); doFps.khung = 0; }
    },
    dung() {
      dungHan = true;
      quanSatCo.disconnect();
      renderer.dispose();
    },
  };
}

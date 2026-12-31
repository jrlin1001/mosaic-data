'use strict';

// Keep the native player and download available even without the chapter shortcuts.
for (const figure of document.querySelectorAll('.walkthrough')) {
  const video = figure.querySelector('video');
  const chapters = figure.querySelector('.chapters');
  if (video && chapters && video.canPlayType('video/mp4')) {
    chapters.hidden = false;
    for (const button of chapters.querySelectorAll('button')) {
      button.onclick = () => {
        video.currentTime = Number(button.dataset.time);
        video.play().catch(() => video.focus());
      };
    }
  }
}

// Each screenshot is still a normal image link if scripting is unavailable.
const modal = document.querySelector('dialog');
if (modal.showModal) {
  for (const link of document.querySelectorAll('.shot')) {
    link.insertAdjacentHTML('beforeend', '<svg aria-hidden="true"><use href="#zoom"/></svg>');
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const image = modal.querySelector('img');
      image.src = link.href;
      image.alt = link.querySelector('img').alt;
      modal.showModal();
      modal.scrollTo(0, 0);
    });
  }
  modal.onclick = () => modal.close();
}

const frames = {
  'ecad-focus': 'Focus Y isolates ECAD in grayscale. The CD45 cutoff stays locked and Y+ includes the double positives.',
  'ecad-selection': 'Color by cluster to see where the same 510 selected cells fall among the eight groups.',
  full: 'Full shows all 10,991 cells, including the low FOXP3 values near the bottom of the plot.',
  draw: 'Place the corners of the region and choose Finish. The last edge will close automatically.',
  cd45: 'The same 112 cells have a mean CD45 intensity of 1,531. The polygon and membership stay fixed when you change Color.',
  drag: 'Drag a rectangle around a group of UMAP points. Release the mouse button to select the enclosed cells.'
};
for (const group of document.querySelectorAll('.compare')) {
  const figure = group.closest('figure');
  const link = figure.querySelector('a');
  const image = link.querySelector('img');
  const caption = figure.querySelector('figcaption');
  const extension = image.getAttribute('src').split('.').pop();
  const original = { alt: image.alt, text: caption.textContent };
  caption.setAttribute('aria-live', 'polite');
  group.hidden = false;
  const buttons = group.querySelectorAll('button');
  for (const button of buttons) {
    button.onclick = () => {
      const name = button.dataset.image;
      for (const other of buttons) other.setAttribute('aria-pressed', String(button === other));
      link.href = image.src = 'assets/' + name + '.' + extension;
      image.alt = frames[name] || original.alt;
      caption.textContent = frames[name] || original.text;
    };
  }
}

// Scroll position also drives the sticky outline when readers use the keyboard.
const sections = Array.from(document.querySelectorAll('article section'));
const items = document.querySelectorAll('.links a, aside a');
const jump = document.querySelector('.jump select');
jump.add(new Option('Choose a section', ''));
for (const link of document.querySelectorAll('aside a')) jump.add(new Option(link.textContent, link.hash));
jump.onchange = () => {
  if (jump.value) location.hash = jump.value;
  jump.selectedIndex = 0;
};
jump.parentElement.hidden = false;
const group = {join:'start', 'gate-2d':'gate-1d', 'tissue-check':'gate-1d', auto:'gate-1d',
  manager:'gate-1d', 'gate-range':'batch', compare:'umap', roi:'umap', qc:'umap', 'your-data':'help'};
let current;
function updateOutline() {
  let id = sections[0].id;
  const edge = document.querySelector('header').offsetHeight + 72;
  for (const section of sections) if (section.getBoundingClientRect().top <= edge) id = section.id;
  if (innerHeight + scrollY >= document.documentElement.scrollHeight - 2) id = 'help';
  if (id === current) return;
  current = id;
  for (const item of items) {
    const target = item.closest('aside') ? id : group[id] || id;
    if (item.hash === '#' + target) {
      item.setAttribute('aria-current', 'location');
      const nav = item.closest('aside nav');
      if (nav && (item.offsetTop < nav.scrollTop || item.offsetTop + item.offsetHeight > nav.scrollTop + nav.clientHeight))
        nav.scrollTop = item.offsetTop - nav.clientHeight / 2;
    }
    else item.removeAttribute('aria-current');
  }
}
updateOutline();
addEventListener('scroll', updateOutline, { passive: true });
addEventListener('resize', updateOutline);

// Both examples join the packaged measurements to Exemplar-001 centroids by CellID.
async function numericRows(file) {
  const response = await fetch('assets/' + file);
  if (!response.ok) throw new Error(file);
  return (await response.text()).trim().split(/\r?\n/).slice(1).map(line => line.split(',').map(Number));
}
const positions = numericRows('cells.csv');
// The tissue image covers [0, 628, 2511, 2511] in the full-resolution mask.
const tissuePoint = (x, y) => [(x + .5) / 2511, (y + .5 - 628) / 2511];

async function practice() {
  const [rows, markers] = await Promise.all([positions, numericRows('markers.csv')]);
  const byID = new Map(markers.map(([id, x, y]) => [id, [x, y]]));
  const slider = document.getElementById('threshold');
  const results = document.getElementById('results');
  const plot = document.getElementById('gate-plot');
  const graph = plot.getContext('2d');
  const dots = document.getElementById('centers').getContext('2d');
  const initial = slider.defaultValue;
  const fixed = Math.log(1500);
  // Fitted log bounds from v1.3.1 for this slide. The 15 zeros and 15 low
  // ECAD outliers stay in the denominator for every adjustment.
  const xPos = x => 53 + (x - 5.479537) * 326 / (8.436976 - 5.479537);
  const yPos = y => 335 - (y - 6.647258) * 308 / (8.963497 - 6.647258);
  const cells = rows.map(([id, x, y]) => {
    const [cd45, ecad] = byID.get(id);
    const [tx, ty] = tissuePoint(x,y);
    return {positive: cd45 >= 1500, target: ecad, x: xPos(Math.log(cd45)), y: yPos(Math.log(ecad)),
            tx: tx * 814, ty: ty * 814};
  });
  const parent = cells.filter(c => c.positive).length;
  const percent = (n, total) => (100*n/total).toFixed(1)+'%';
  const border = xPos(fixed);
  graph.scale(2,2);
  function line(x1,y1,x2,y2,color,width=1) {
    graph.beginPath();
    graph.moveTo(x1,y1);
    graph.lineTo(x2,y2);
    graph.strokeStyle = color;
    graph.lineWidth = width;
    graph.stroke();
  }
  function draw() {
    const value = slider.valueAsNumber;
    const raw = value === +initial ? 1500 : Math.exp(value);
    const y = yPos(value);
    let both = 0;
    graph.clearRect(0,0,400,400);
    dots.clearRect(0,0,814,814);
    graph.fillStyle = '#ffd86712';
    graph.fillRect(border,27,379-border,y-27);
    graph.font = '15px Inter, sans-serif';
    graph.fillStyle = '#c0bfd4';
    graph.textAlign = 'center';
    for (const x of [5.5,6.2,6.9,7.6,8.3]) {
      line(xPos(x),27,xPos(x),335,'#363647');
      graph.fillText(x.toFixed(1), xPos(x),356);
    }
    graph.textAlign = 'right';
    for (const tick of [6.7,7.2,7.7,8.2,8.7]) {
      line(53,yPos(tick),379,yPos(tick),'#363647');
      graph.fillText(tick.toFixed(1), 43,yPos(tick)+5);
    }
    graph.font = '700 16px Inter, sans-serif';
    graph.fillStyle = '#8af1ce';
    graph.textAlign = 'center';
    graph.fillText('ln(CD45) ≥ 7.31322',215,384);
    graph.fillStyle = '#ff9bb0';
    graph.fillText('ln(ECAD)',84,19);
    const palette = ['#8588abac','#ff809ead','#66e1c7af','#ffe477'];
    dots.fillStyle = palette[3];
    dots.strokeStyle = '#181524bd';
    dots.lineWidth = 1.6;
    let last;
    for (const cell of cells) {
      const group = (cell.positive ? 2 : 0) + (cell.target >= raw ? 1 : 0);
      if (group === 3) {
        both++;
        dots.beginPath();
        dots.arc(cell.tx,cell.ty,3.9,0,Math.PI*2);
        dots.stroke();
        dots.fill();
      }
      if (cell.y > 335) continue;
      if (last !== group) graph.fillStyle = palette[group];
      last = group;
      graph.fillRect(cell.x-1.2,cell.y-1.2,2.4,2.4);
    }
    graph.setLineDash([5,4]);
    line(border,27,border,335,'#9cf7df',2);
    graph.setLineDash([]);
    line(53,y,379,y,'#200e23',4);
    line(53,y,379,y,'#ff93ad',2);
    graph.beginPath();
    graph.arc(border,y,6,0,Math.PI*2);
    graph.fillStyle = 'white';
    graph.fill();
    graph.strokeStyle = '#231b32';
    graph.lineWidth = 2;
    graph.stroke();
    document.getElementById('cutoff').textContent = value.toFixed(6).replace(/0$/, "");
    const label = document.createElement('strong');
    label.textContent = both.toLocaleString('en-US') + ' double positive';
    results.replaceChildren(label, percent(both,cells.length)+' of all cells · '+percent(both,parent)+' of CD45+');
  }
  slider.addEventListener('input',draw);
  slider.addEventListener('keydown',event => {
    const step = {ArrowLeft:-1,ArrowDown:-1,ArrowRight:1,ArrowUp:1}[event.key];
    if (!step) return;
    event.preventDefault();
    slider.valueAsNumber += step * (event.shiftKey ? .1 : .01);
    draw();
  });
  function drag(event) {
    const box = plot.getBoundingClientRect();
    const position = 400 * (event.clientY - box.top) / box.height;
    slider.valueAsNumber = 6.647258 + (335 - position) / 308 * (8.963497 - 6.647258);
    draw();
  }
  plot.onpointerdown = event => {
    if (!event.isPrimary || event.button !== 0) return;
    plot.setPointerCapture(event.pointerId);
    drag(event);
  };
  plot.onpointermove = event => {
    if (plot.hasPointerCapture(event.pointerId)) drag(event);
  };
  document.getElementById('restart').onclick = () => { slider.value = initial; draw(); };
  await document.querySelector('.map img').decode();
  draw();
  document.getElementById('lab-still').hidden = true;
  document.getElementById('lab').hidden = false;
  document.getElementById('lab-note').textContent = 'Drag the pink line or slider. Yellow dots mark double-positive cells.';
}
practice().catch(() => { /* Keep the static gate screenshot and caption. */ });

async function preview() {
  const rows = await positions;
  const colors = ['#47eab4', '#ff6aa6', '#ffeb70', '#efab4a', '#e7a5e2', '#56b7c9', '#ad91ff', '#8ecbff'];
  const tissue = document.getElementById('tissue');
  const plot = document.getElementById('embedding');
  const canvas = plot.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const ids = new Map();
  const x = rows.map(row => row[3]), y = rows.map(row => row[4]);
  const left = Math.min(...x), right = Math.max(...x), bottom = Math.min(...y), top = Math.max(...y);
  const scale = .88 / Math.max(right - left, top - bottom);
  ctx.scale(canvas.width, canvas.height);
  for (const [id, cx, cy, u, v, group] of rows) {
    const [tx,ty] = tissuePoint(cx,cy);
    const px = .5 + (u - (left + right)/2)*scale;
    const py = .5 - (v - (bottom + top)/2)*scale;
    ids.set(id, { id, group, tissue: [tx, ty], embedding: [px, py] });
    ctx.fillStyle = colors[group-1];
    ctx.beginPath();
    ctx.arc(px, py, .0044, 0, 2*Math.PI);
    ctx.fill();
  }

  const output = document.getElementById('cell');
  function select(cell) {
    for (const pane of [tissue, plot]) {
      const [x, y] = cell[pane.id];
      const target = pane.querySelector('.target');
      target.style.left = x * 100 + '%';
      target.style.top = y * 100 + '%';
    }
    const group = document.createElement('span');
    group.style.setProperty('--group', colors[cell.group - 1]);
    group.textContent = 'Group ' + cell.group;
    output.replaceChildren('Cell ' + cell.id, group);
  }
  for (const pane of [tissue, plot]) {
    pane.onclick = event => {
      const bounds = pane.getBoundingClientRect();
      const x = (event.clientX - bounds.left) / bounds.width;
      const y = (event.clientY - bounds.top) / bounds.height;
      let nearest, best = Infinity;
      for (const cell of ids.values()) {
        const [a, b] = cell[pane.id];
        const d = (a-x)**2 + (b-y)**2;
        if (d < best) { nearest = cell; best = d; }
      }
      select(nearest);
    };
  }
  // Keyboard users can trace one representative from each of the eight groups.
  const examples = [2221, 4932, 8768, 5754, 7261, 7535, 1096, 5480];
  let index = 0;
  document.getElementById('next').onclick = () => {
    index = (index+1) % examples.length;
    select(ids.get(examples[index]));
  };
  await tissue.querySelector('img').decode();
  select(ids.get(examples[0]));
  document.getElementById('fallback').hidden = true;
  document.getElementById('example').hidden = false;
  document.getElementById('hint').textContent = 'Exemplar-001  ·  Click either view to match a cell.';
}
preview().catch(() => { /* Keep the static ROI example. */ });

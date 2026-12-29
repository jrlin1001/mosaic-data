'use strict';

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
let current;
function updateOutline() {
  let id = sections[0].id;
  const edge = document.querySelector('header').offsetHeight + 72;
  for (const section of sections) if (section.getBoundingClientRect().top <= edge) id = section.id;
  if (innerHeight + scrollY >= document.documentElement.scrollHeight - 2) id = 'help';
  if (id === current) return;
  current = id;
  for (const item of items) {
    const target = item.closest('aside') || ['help','your-data'].includes(id) ? id : 'start';
    if (item.hash === '#' + target) item.setAttribute('aria-current', 'location');
    else item.removeAttribute('aria-current');
  }
}
updateOutline();
addEventListener('scroll', updateOutline, { passive: true });
addEventListener('resize', updateOutline);

// The preview uses the v1.3.0 demo centroids, UMAP coordinates and group numbers.
// The Tissue canvas capture covers [0, 628, 2511, 2511] in original mask pixels.
async function preview() {
  const response = await fetch('assets/cells.csv');
  if (!response.ok) return;
  const rows = (await response.text()).trim().split(/\r?\n/).slice(1).map(line => line.split(',').map(Number));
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
    const tx = (cx + .5) / 2511, ty = (cy + .5 - 628) / 2511;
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
preview().catch(() => { /* The static ROI example and all five steps remain available. */ });

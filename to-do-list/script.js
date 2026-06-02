const todoForm = document.getElementById('todoForm');
const titleInput = document.getElementById('todoTitle');
const descriptionInput = document.getElementById('todoDescription');
const priorityInput = document.getElementById('todoPriority');
const submitButton = document.getElementById('submitButton');
const cancelEditButton = document.getElementById('cancelEditButton');
const todoList = document.getElementById('todoList');
const emptyState = document.getElementById('emptyState');
const taskSummary = document.getElementById('taskSummary');
const todayDate = document.getElementById('todayDate');
const filterButtons = document.querySelectorAll('.filter-button');
const sortOption = document.getElementById('sortOption');
const paletteButtons = document.querySelectorAll('.palette-option');

const todayKey = getTodayStorageKey();
const paletteStorageKey = 'todo-list-color-palette';
let tasks = loadTasks();
let currentFilter = 'all';
let editingTaskId = null;

const palettes = [
  { id: 'blush', pageStart: '#fff1f2', pageEnd: '#fee2e2', surface: 'rgba(255,255,255,0.88)', surfaceSoft: 'rgba(248,250,252,0.95)', accentStart: '#f9a8d4', accentEnd: '#f472b6', buttonText: '#ffffff' },
  { id: 'peach', pageStart: '#ffedd5', pageEnd: '#fef3c7', surface: 'rgba(255,255,255,0.88)', surfaceSoft: 'rgba(255,247,237,0.92)', accentStart: '#fb7185', accentEnd: '#f59e0b', buttonText: '#ffffff' },
  { id: 'lavender', pageStart: '#ede9fe', pageEnd: '#f5d0fe', surface: 'rgba(255,255,255,0.88)', surfaceSoft: 'rgba(245,243,255,0.95)', accentStart: '#8b5cf6', accentEnd: '#a78bfa', buttonText: '#ffffff' },
  { id: 'mint', pageStart: '#d1fae5', pageEnd: '#a7f3d0', surface: 'rgba(255,255,255,0.88)', surfaceSoft: 'rgba(237,249,241,0.96)', accentStart: '#34d399', accentEnd: '#22c55e', buttonText: '#ffffff' },
  { id: 'sky', pageStart: '#bae6fd', pageEnd: '#bfdbfe', surface: 'rgba(255,255,255,0.88)', surfaceSoft: 'rgba(239,246,255,0.96)', accentStart: '#38bdf8', accentEnd: '#0ea5e9', buttonText: '#ffffff' },
  { id: 'teal', pageStart: '#ccfbf1', pageEnd: '#d9f99d', surface: 'rgba(255,255,255,0.88)', surfaceSoft: 'rgba(236,254,243,0.95)', accentStart: '#2dd4bf', accentEnd: '#14b8a6', buttonText: '#ffffff' },
  { id: 'lemon', pageStart: '#fef9c3', pageEnd: '#fef3c7', surface: 'rgba(255,255,255,0.88)', surfaceSoft: 'rgba(255,251,235,0.95)', accentStart: '#facc15', accentEnd: '#f59e0b', buttonText: '#1f2937' },
  { id: 'orchid', pageStart: '#f5d0fe', pageEnd: '#fbcfe8', surface: 'rgba(255,255,255,0.88)', surfaceSoft: 'rgba(255,240,249,0.95)', accentStart: '#ec4899', accentEnd: '#c084fc', buttonText: '#ffffff' },
  { id: 'sage', pageStart: '#dcfce7', pageEnd: '#d9f99d', surface: 'rgba(255,255,255,0.88)', surfaceSoft: 'rgba(247,254,243,0.95)', accentStart: '#4ade80', accentEnd: '#22c55e', buttonText: '#1f2937' },
  { id: 'coral', pageStart: '#fed7aa', pageEnd: '#fecaca', surface: 'rgba(255,255,255,0.88)', surfaceSoft: 'rgba(255,247,242,0.95)', accentStart: '#fb7185', accentEnd: '#f97316', buttonText: '#ffffff' },
];

const activePaletteId = loadPalette();

renderDate();
renderTasks();

paletteButtons.forEach((button) => button.addEventListener('click', () => applyPalette(button.dataset.palette)));

todoForm.addEventListener('submit', handleFormSubmit);
cancelEditButton.addEventListener('click', resetForm);
filterButtons.forEach((button) => button.addEventListener('click', handleFilterChange));
sortOption.addEventListener('change', renderTasks);

function getTodayStorageKey() {
  const now = new Date();
  const dateKey = now.toLocaleDateString('ko-KR', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  });
  return `todo-list-${dateKey}`;
}

function renderDate() {
  const now = new Date();
  const formatted = now.toLocaleDateString('ko-KR', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    weekday: 'long',
  });
  todayDate.textContent = formatted;
}

function loadPalette() {
  const savedPalette = localStorage.getItem(paletteStorageKey);
  const palette = palettes.find((item) => item.id === savedPalette) || palettes[0];
  applyPalette(palette.id, true);
  return palette.id;
}

function applyPalette(paletteId, skipSave = false) {
  const palette = palettes.find((item) => item.id === paletteId) || palettes[0];
  if (!skipSave) {
    localStorage.setItem(paletteStorageKey, palette.id);
  }

  document.documentElement.style.setProperty('--page-bg-start', palette.pageStart);
  document.documentElement.style.setProperty('--page-bg-end', palette.pageEnd);
  document.documentElement.style.setProperty('--surface', palette.surface);
  document.documentElement.style.setProperty('--surface-soft', palette.surfaceSoft);
  document.documentElement.style.setProperty('--accent-start', palette.accentStart);
  document.documentElement.style.setProperty('--accent-end', palette.accentEnd);
  document.documentElement.style.setProperty('--button-text', palette.buttonText);

  paletteButtons.forEach((button) => {
    const isActive = button.dataset.palette === palette.id;
    button.classList.toggle('active', isActive);
    button.setAttribute('aria-pressed', isActive ? 'true' : 'false');
  });
}

function loadTasks() {
  const stored = localStorage.getItem(todayKey);
  return stored ? JSON.parse(stored) : [];
}

function saveTasks() {
  localStorage.setItem(todayKey, JSON.stringify(tasks));
}

function handleFormSubmit(event) {
  event.preventDefault();
  const title = titleInput.value.trim();
  const description = descriptionInput.value.trim();
  const priority = priorityInput.value;

  if (!title) {
    titleInput.focus();
    return;
  }

  if (editingTaskId) {
    updateTask(editingTaskId, { title, description, priority });
  } else {
    addTask({ title, description, priority });
  }

  resetForm();
  renderTasks();
}

function addTask({ title, description, priority }) {
  const task = {
    id: Date.now().toString(),
    title,
    description,
    priority,
    done: false,
    createdAt: new Date().toISOString(),
  };
  tasks.unshift(task);
  saveTasks();
}

function updateTask(id, updates) {
  tasks = tasks.map((task) => (task.id === id ? { ...task, ...updates } : task));
  saveTasks();
}

function deleteTask(id) {
  tasks = tasks.filter((task) => task.id !== id);
  saveTasks();
  renderTasks();
}

function toggleComplete(id) {
  tasks = tasks.map((task) => (task.id === id ? { ...task, done: !task.done } : task));
  saveTasks();
  renderTasks();
}

function handleFilterChange(event) {
  filterButtons.forEach((button) => button.classList.remove('active'));
  event.currentTarget.classList.add('active');
  currentFilter = event.currentTarget.dataset.filter;
  renderTasks();
}

function handleEdit(id) {
  const task = tasks.find((task) => task.id === id);
  if (!task) return;
  editingTaskId = id;
  titleInput.value = task.title;
  descriptionInput.value = task.description;
  priorityInput.value = task.priority;
  submitButton.textContent = '수정 저장';
  cancelEditButton.classList.remove('hidden');
  titleInput.focus();
}

function resetForm() {
  editingTaskId = null;
  todoForm.reset();
  
  priorityInput.value = 'Medium';
  submitButton.textContent = '할일 추가';
  cancelEditButton.classList.add('hidden');
}

function getFilteredTasks() {
  return tasks.filter((task) => {
    if (currentFilter === 'active') return !task.done;
    if (currentFilter === 'completed') return task.done;
    return true;
  });
}

function sortTasks(array) {
  const option = sortOption.value;
  if (option === 'priority') {
    const order = { High: 1, Medium: 2, Low: 3 };
    return [...array].sort((a, b) => order[a.priority] - order[b.priority]);
  }
  return [...array].sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
}

function renderTasks() {
  const filtered = sortTasks(getFilteredTasks());
  todoList.innerHTML = '';

  if (!filtered.length) {
    emptyState.classList.remove('hidden');
    taskSummary.textContent = `전체 ${tasks.length}개 · 완료 ${tasks.filter((task) => task.done).length}개`;
    return;
  }

  emptyState.classList.add('hidden');
  taskSummary.textContent = `전체 ${tasks.length}개 · 완료 ${tasks.filter((task) => task.done).length}개`;

  filtered.forEach((task) => {
    const item = document.createElement('li');
    item.className = `todo-card${task.done ? ' completed' : ''}`;

    const titleHeader = document.createElement('div');
    titleHeader.className = 'todo-card-header';

    const title = document.createElement('h3');
    title.className = `todo-title${task.done ? ' completed' : ''}`;
    title.textContent = task.title;
    titleHeader.appendChild(title);

    const actionGroup = document.createElement('div');
    actionGroup.className = 'todo-actions';

    const completeButton = document.createElement('button');
    completeButton.className = 'complete';
    completeButton.textContent = task.done ? '완료 취소' : '완료';
    completeButton.addEventListener('click', () => toggleComplete(task.id));
    actionGroup.appendChild(completeButton);

    const editButton = document.createElement('button');
    editButton.className = 'edit';
    editButton.textContent = '수정';
    editButton.addEventListener('click', () => handleEdit(task.id));
    actionGroup.appendChild(editButton);

    const deleteButton = document.createElement('button');
    deleteButton.className = 'delete';
    deleteButton.textContent = '삭제';
    deleteButton.addEventListener('click', () => deleteTask(task.id));
    actionGroup.appendChild(deleteButton);

    titleHeader.appendChild(actionGroup);
    item.appendChild(titleHeader);

    const meta = document.createElement('div');
    meta.className = 'todo-meta';
    meta.innerHTML = `
      <span class="priority-badge priority-${task.priority}">${task.priority}</span>
      <span>등록: ${new Date(task.createdAt).toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' })}</span>
      <span>${task.done ? '완료됨' : '진행중'}</span>
    `;
    item.appendChild(meta);

    if (task.description) {
      const description = document.createElement('p');
      description.className = 'todo-description';
      description.textContent = task.description;
      item.appendChild(description);
    }

    todoList.appendChild(item);
  });
}

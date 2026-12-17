import { clearElement } from './ui.js';

let modalState = null;

function ensureModalElements() {
  let backdrop = document.getElementById('edupequePickerModal');
  if (backdrop) {
    return backdrop;
  }

  backdrop = document.createElement('div');
  backdrop.id = 'edupequePickerModal';
  backdrop.className = 'picker-modal-backdrop hidden';
  backdrop.setAttribute('role', 'dialog');
  backdrop.setAttribute('aria-modal', 'true');
  backdrop.setAttribute('aria-labelledby', 'pickerModalTitle');

  const card = document.createElement('div');
  card.className = 'picker-modal-card';

  const header = document.createElement('div');
  header.className = 'picker-modal-header';

  const title = document.createElement('h2');
  title.id = 'pickerModalTitle';
  title.className = 'picker-modal-title';

  const closeBtn = document.createElement('button');
  closeBtn.type = 'button';
  closeBtn.id = 'pickerModalCloseBtn';
  closeBtn.className = 'btn btn-secondary btn-sm';
  closeBtn.setAttribute('aria-label', 'Cerrar selector');
  closeBtn.textContent = '×';

  header.appendChild(title);
  header.appendChild(closeBtn);

  const body = document.createElement('div');
  body.className = 'picker-modal-body';

  const filtersWrap = document.createElement('div');
  filtersWrap.id = 'pickerModalFilters';
  filtersWrap.className = 'picker-modal-filters';

  const searchInput = document.createElement('input');
  searchInput.type = 'search';
  searchInput.id = 'pickerModalSearch';
  searchInput.className = 'form-control';
  searchInput.maxLength = 100;
  searchInput.style.flex = '1 1 240px';
  filtersWrap.appendChild(searchInput);

  const statusText = document.createElement('div');
  statusText.id = 'pickerModalStatus';
  statusText.className = 'text-secondary';
  statusText.style.fontSize = '0.82rem';

  const resultsList = document.createElement('div');
  resultsList.id = 'pickerModalResults';
  resultsList.className = 'picker-results-list';

  const paginationWrap = document.createElement('div');
  paginationWrap.id = 'pickerModalPagination';
  paginationWrap.className = 'pagination-bar hidden';
  const pageInfo = document.createElement('span');
  pageInfo.id = 'pickerModalPageInfo';
  const pageBtns = document.createElement('div');
  pageBtns.id = 'pickerModalPageBtns';
  pageBtns.className = 'pagination-pages';
  paginationWrap.appendChild(pageInfo);
  paginationWrap.appendChild(pageBtns);

  body.appendChild(filtersWrap);
  body.appendChild(statusText);
  body.appendChild(resultsList);
  body.appendChild(paginationWrap);

  const footer = document.createElement('div');
  footer.className = 'picker-modal-footer';

  const selectedLabel = document.createElement('div');
  selectedLabel.id = 'pickerModalSelectedLabel';
  selectedLabel.className = 'text-secondary';
  selectedLabel.style.fontSize = '0.84rem';
  selectedLabel.style.fontWeight = '700';

  const actions = document.createElement('div');
  actions.className = 'picker-footer-actions';

  const emptyBtn = document.createElement('button');
  emptyBtn.type = 'button';
  emptyBtn.id = 'pickerModalEmptyBtn';
  emptyBtn.className = 'btn btn-secondary btn-sm hidden';

  const cancelBtn = document.createElement('button');
  cancelBtn.type = 'button';
  cancelBtn.id = 'pickerModalCancelBtn';
  cancelBtn.className = 'btn btn-secondary';
  cancelBtn.textContent = 'Cancelar';

  const confirmBtn = document.createElement('button');
  confirmBtn.type = 'button';
  confirmBtn.id = 'pickerModalConfirmBtn';
  confirmBtn.className = 'btn btn-primary';
  confirmBtn.textContent = 'Confirmar';

  actions.appendChild(emptyBtn);
  actions.appendChild(cancelBtn);
  actions.appendChild(confirmBtn);
  footer.appendChild(selectedLabel);
  footer.appendChild(actions);

  card.appendChild(header);
  card.appendChild(body);
  card.appendChild(footer);
  backdrop.appendChild(card);
  document.body.appendChild(backdrop);

  closeBtn.addEventListener('click', closeSelectorModal);
  cancelBtn.addEventListener('click', closeSelectorModal);
  backdrop.addEventListener('click', (event) => {
    if (event.target === backdrop) {
      closeSelectorModal();
    }
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && modalState && !backdrop.classList.contains('hidden')) {
      closeSelectorModal();
    }
  });

  return backdrop;
}

export function closeSelectorModal() {
  const backdrop = document.getElementById('edupequePickerModal');
  if (backdrop) {
    backdrop.classList.add('hidden');
  }
  modalState = null;
}

function updateFooterSelection() {
  if (!modalState) {
    return;
  }
  const selectedLabel = document.getElementById('pickerModalSelectedLabel');
  const confirmBtn = document.getElementById('pickerModalConfirmBtn');
  if (modalState.pendingCleared) {
    selectedLabel.textContent = modalState.emptyLabel || 'Sin selección';
    confirmBtn.disabled = false;
    return;
  }
  if (modalState.pendingItem) {
    const info = modalState.renderItem(modalState.pendingItem);
    selectedLabel.textContent = `Seleccionado: ${info.title}`;
    confirmBtn.disabled = false;
  } else {
    selectedLabel.textContent = 'Ningún elemento seleccionado';
    confirmBtn.disabled = !modalState.allowEmpty;
  }
}

function renderPickerPagination(pagination) {
  const wrap = document.getElementById('pickerModalPagination');
  const info = document.getElementById('pickerModalPageInfo');
  const btns = document.getElementById('pickerModalPageBtns');
  clearElement(btns);

  if (!pagination || pagination.totalPages <= 1) {
    wrap.classList.add('hidden');
    return;
  }

  wrap.classList.remove('hidden');
  info.textContent = `Página ${pagination.page} de ${pagination.totalPages} · ${pagination.total} resultados`;

  if (pagination.page > 1) {
    const prevBtn = document.createElement('button');
    prevBtn.type = 'button';
    prevBtn.className = 'page-btn';
    prevBtn.textContent = '← Anterior';
    prevBtn.addEventListener('click', () => {
      modalState.page = pagination.page - 1;
      loadModalItems();
    });
    btns.appendChild(prevBtn);
  }

  const start = Math.max(1, pagination.page - 2);
  const end = Math.min(pagination.totalPages, start + 4);
  for (let p = start; p <= end; p += 1) {
    const pBtn = document.createElement('button');
    pBtn.type = 'button';
    pBtn.className = `page-btn${p === pagination.page ? ' active' : ''}`;
    pBtn.textContent = String(p);
    pBtn.addEventListener('click', () => {
      modalState.page = p;
      loadModalItems();
    });
    btns.appendChild(pBtn);
  }

  if (pagination.page < pagination.totalPages) {
    const nextBtn = document.createElement('button');
    nextBtn.type = 'button';
    nextBtn.className = 'page-btn';
    nextBtn.textContent = 'Siguiente →';
    nextBtn.addEventListener('click', () => {
      modalState.page = pagination.page + 1;
      loadModalItems();
    });
    btns.appendChild(nextBtn);
  }
}

function renderPickerItems(items, pagination) {
  if (!modalState) {
    return;
  }
  const resultsList = document.getElementById('pickerModalResults');
  const statusText = document.getElementById('pickerModalStatus');
  clearElement(resultsList);

  const total = pagination ? pagination.total : items.length;
  statusText.textContent =
    total === 0
      ? 'No se encontraron resultados con el criterio actual.'
      : `Mostrando ${items.length} de ${total} elementos`;

  if (items.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'empty-state';
    empty.style.padding = '24px 16px';
    const p = document.createElement('p');
    p.style.marginBottom = '0';
    p.textContent = 'Prueba con otro nombre, cédula, código de aula, curso o paralelo.';
    empty.appendChild(p);
    resultsList.appendChild(empty);
    renderPickerPagination(null);
    return;
  }

  items.forEach((item) => {
    const info = modalState.renderItem(item);
    const btn = document.createElement('button');
    btn.type = 'button';
    const isSelected =
      !modalState.pendingCleared &&
      modalState.pendingId !== null &&
      String(info.id) === String(modalState.pendingId);
    btn.className = `picker-item-btn${isSelected ? ' is-selected' : ''}`;

    const main = document.createElement('div');
    main.className = 'picker-item-main';
    const titleEl = document.createElement('div');
    titleEl.className = 'picker-item-title';
    titleEl.textContent = info.title;
    main.appendChild(titleEl);

    if (info.subtitle) {
      const subEl = document.createElement('div');
      subEl.className = 'picker-item-sub';
      subEl.textContent = info.subtitle;
      main.appendChild(subEl);
    }

    btn.appendChild(main);
    if (info.badge) {
      const badge = document.createElement('span');
      badge.className = info.badgeClass || 'badge badge-lavender';
      badge.textContent = info.badge;
      btn.appendChild(badge);
    }

    btn.addEventListener('click', () => {
      modalState.pendingId = info.id;
      modalState.pendingItem = item;
      modalState.pendingCleared = false;
      renderPickerItems(items, pagination);
      updateFooterSelection();
    });

    btn.addEventListener('dblclick', () => {
      const confirmCb = modalState.onConfirm;
      closeSelectorModal();
      confirmCb(item);
    });

    resultsList.appendChild(btn);
  });

  renderPickerPagination(pagination);
}

async function loadModalItems() {
  if (!modalState) {
    return;
  }
  const currentState = modalState;
  const statusText = document.getElementById('pickerModalStatus');
  const resultsList = document.getElementById('pickerModalResults');
  statusText.textContent = 'Buscando en registros...';

  try {
    if (currentState.fetchItems) {
      const res = await currentState.fetchItems({
        search: currentState.search,
        filters: currentState.filterValues,
        page: currentState.page
      });
      if (modalState !== currentState) {
        return;
      }
      const items = res.items || [];
      if (!currentState.pendingItem && currentState.pendingId !== null) {
        const match = items.find(
          (item) => String(currentState.renderItem(item).id) === String(currentState.pendingId)
        );
        if (match) {
          currentState.pendingItem = match;
          updateFooterSelection();
        }
      }
      renderPickerItems(items, res.pagination || null);
      return;
    }

    const q = currentState.search.trim().toLowerCase();
    const filtered = (currentState.staticItems || []).filter((item) => {
      if (currentState.filterPredicate && !currentState.filterPredicate(item, currentState.filterValues)) {
        return false;
      }
      if (!q) {
        return true;
      }
      const info = currentState.renderItem(item);
      const haystack = `${info.title} ${info.subtitle || ''} ${info.searchText || ''}`.toLowerCase();
      return haystack.includes(q);
    });

    const pageSize = currentState.pageSize || 10;
    const total = filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));
    const safePage = Math.min(currentState.page, totalPages);
    const start = (safePage - 1) * pageSize;
    const slice = filtered.slice(start, start + pageSize);
    renderPickerItems(slice, { total, page: safePage, pageSize, totalPages });
  } catch (error) {
    clearElement(resultsList);
    statusText.textContent = error.message || 'No se pudieron cargar los resultados.';
  }
}

function mountModalFilters(filtersWrap, filters, filterValues) {
  Array.from(filtersWrap.querySelectorAll('.picker-extra-filter')).forEach((el) => el.remove());

  filters.forEach((f) => {
    filterValues[f.key] = f.initialValue || '';
    const sel = document.createElement('select');
    sel.className = 'form-control picker-extra-filter';
    sel.style.flex = '0 1 180px';
    sel.setAttribute('aria-label', f.label);

    (f.options || []).forEach((optData) => {
      const opt = document.createElement('option');
      opt.value = optData.value;
      opt.textContent = optData.label;
      if (String(optData.value) === String(filterValues[f.key])) {
        opt.selected = true;
      }
      sel.appendChild(opt);
    });

    sel.addEventListener('change', () => {
      if (!modalState) {
        return;
      }
      modalState.filterValues[f.key] = sel.value;
      modalState.page = 1;
      loadModalItems();
    });
    filtersWrap.appendChild(sel);
  });
}

function bindModalFooterButtons(emptyBtn, confirmBtn, allowEmpty, emptyLabel) {
  if (allowEmpty) {
    emptyBtn.classList.remove('hidden');
    emptyBtn.textContent = emptyLabel;
    emptyBtn.onclick = () => {
      if (!modalState) {
        return;
      }
      const cb = modalState.onConfirm;
      closeSelectorModal();
      cb(null);
    };
  } else {
    emptyBtn.classList.add('hidden');
    emptyBtn.onclick = null;
  }

  confirmBtn.onclick = () => {
    if (!modalState) {
      return;
    }
    if (modalState.pendingCleared) {
      const cb = modalState.onConfirm;
      closeSelectorModal();
      cb(null);
      return;
    }
    if (modalState.pendingItem) {
      const item = modalState.pendingItem;
      const cb = modalState.onConfirm;
      closeSelectorModal();
      cb(item);
    }
  };
}

function resolveInitialPendingItem(items, pendingId, selectedItem, renderItem) {
  if (selectedItem) {
    return selectedItem;
  }
  if (!items || pendingId === null) {
    return null;
  }
  return items.find((it) => String(renderItem(it).id) === String(pendingId)) || null;
}

function bindModalSearchInput(searchInput) {
  let debounceTimer = null;
  searchInput.oninput = () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      if (!modalState) {
        return;
      }
      modalState.search = searchInput.value;
      modalState.page = 1;
      loadModalItems();
    }, 200);
  };
}

export function openSelectorModal(options) {
  const {
    title,
    searchPlaceholder = 'Buscar...',
    filters = [],
    fetchItems = null,
    items = null,
    filterPredicate = null,
    renderItem,
    selectedId = null,
    selectedItem = null,
    allowEmpty = false,
    emptyLabel = 'Sin asignar',
    pageSize = 10,
    onConfirm
  } = options;

  const backdrop = ensureModalElements();
  const titleEl = document.getElementById('pickerModalTitle');
  const filtersWrap = document.getElementById('pickerModalFilters');
  const searchInput = document.getElementById('pickerModalSearch');
  const emptyBtn = document.getElementById('pickerModalEmptyBtn');
  const confirmBtn = document.getElementById('pickerModalConfirmBtn');

  titleEl.textContent = title;
  searchInput.placeholder = searchPlaceholder;
  searchInput.value = '';

  const filterValues = {};
  const hasSelectedId = selectedId !== undefined && selectedId !== null && selectedId !== '';
  const pendingId = hasSelectedId ? selectedId : null;
  modalState = {
    search: '',
    filterValues,
    page: 1,
    pageSize,
    fetchItems,
    staticItems: items,
    filterPredicate,
    renderItem,
    pendingId,
    pendingItem: resolveInitialPendingItem(items, pendingId, selectedItem, renderItem),
    pendingCleared: false,
    allowEmpty,
    emptyLabel,
    onConfirm
  };

  mountModalFilters(filtersWrap, filters, filterValues);
  bindModalSearchInput(searchInput);
  bindModalFooterButtons(emptyBtn, confirmBtn, allowEmpty, emptyLabel);
  updateFooterSelection();
  backdrop.classList.remove('hidden');
  loadModalItems();
  setTimeout(() => searchInput.focus(), 40);
}

import { apiRequest } from '../api.js';
import { resolvePath } from '../config.js';

const PAIRS = [
  { id: 1, symbol: '🦊', label: 'Zorrito' },
  { id: 2, symbol: '🌻', label: 'Girasol' },
  { id: 3, symbol: '🦋', label: 'Mariposa' }
];

const memoryBoard = document.getElementById('memoryBoard');
const retryModal = document.getElementById('retryModal');
const btnSeguirJugando = document.getElementById('btnSeguirJugando');
const btnReiniciarJuego = document.getElementById('btnReiniciarJuego');

let cards = [];
let flippedIndices = [];
let matchedPairIds = new Set();
let attempts = 0;
let locked = false;
let pendingTimeoutId = null;
let activeAlumnoId = null;

function clearPendingTimeout() {
  if (pendingTimeoutId !== null) {
    clearTimeout(pendingTimeoutId);
    pendingTimeoutId = null;
  }
}

function shuffle(list) {
  const copy = [...list];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

function renderBoard() {
  while (memoryBoard.firstChild) {
    memoryBoard.removeChild(memoryBoard.firstChild);
  }

  cards.forEach((card, index) => {
    const isFlipped = flippedIndices.includes(index);
    const isMatched = matchedPairIds.has(card.id);

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `memory-card${isFlipped ? ' revealed' : ''}${isMatched ? ' matched' : ''}`;
    btn.disabled = isMatched || isFlipped || locked;

    const symbol = document.createElement('span');
    symbol.className = 'memory-card-symbol';
    symbol.textContent = isFlipped || isMatched ? card.symbol : '?';

    const caption = document.createElement('span');
    caption.style.fontSize = '0.84rem';
    caption.textContent = isFlipped || isMatched ? card.label : 'Tócame';

    btn.appendChild(symbol);
    btn.appendChild(caption);

    btn.addEventListener('click', () => handleFlip(index));
    memoryBoard.appendChild(btn);
  });
}

async function persistVictoryAndRedirect() {
  if (activeAlumnoId) {
    try {
      await apiRequest(`/api/infantil/alumnos/${encodeURIComponent(activeAlumnoId)}/juegos/resultados`, {
        method: 'POST',
        body: JSON.stringify({
          juegoCodigo: 'BOSQUE_PAREJAS',
          parejasEncontradas: PAIRS.length,
          intentosTotales: attempts,
          estrellas: 3,
          completado: true,
          puntosOtorgados: 15
        })
      });
    } catch {
      // Continuar a pantalla de resultados incluso si falla el guardado en vista previa
    }
  }
  const suffix = activeAlumnoId ? `?alumnoId=${encodeURIComponent(activeAlumnoId)}` : '';
  window.location.href = resolvePath(`/pages/familia/juego-resultados.html${suffix}`);
}

function handleFlip(index) {
  if (locked || flippedIndices.includes(index)) {
    return;
  }

  flippedIndices.push(index);
  renderBoard();

  if (flippedIndices.length === 2) {
    attempts += 1;
    locked = true;
    const [firstIdx, secondIdx] = flippedIndices;
    const firstCard = cards[firstIdx];
    const secondCard = cards[secondIdx];

    if (firstCard.id === secondCard.id) {
      matchedPairIds.add(firstCard.id);
      const badge = document.getElementById(`pairBadge${firstCard.id}`);
      if (badge) {
        badge.className = 'badge badge-mint';
        badge.textContent = `Pareja ${firstCard.id} ✓`;
      }
      flippedIndices = [];
      locked = false;
      renderBoard();

      if (matchedPairIds.size === PAIRS.length) {
        clearPendingTimeout();
        pendingTimeoutId = setTimeout(() => {
          pendingTimeoutId = null;
          persistVictoryAndRedirect();
        }, 500);
      }
    } else {
      clearPendingTimeout();
      pendingTimeoutId = setTimeout(() => {
        pendingTimeoutId = null;
        retryModal.classList.remove('hidden');
      }, 450);
    }
  }
}

function resumeAfterRetry() {
  flippedIndices = [];
  locked = false;
  retryModal.classList.add('hidden');
  renderBoard();
}

function initGame() {
  clearPendingTimeout();
  cards = shuffle([...PAIRS, ...PAIRS]);
  flippedIndices = [];
  matchedPairIds = new Set();
  attempts = 0;
  locked = false;
  [1, 2, 3].forEach((n) => {
    const badge = document.getElementById(`pairBadge${n}`);
    if (badge) {
      badge.className = 'badge badge-lavender';
      badge.textContent = `Pareja ${n}`;
    }
  });
  retryModal.classList.add('hidden');
  renderBoard();
}

btnSeguirJugando.addEventListener('click', resumeAfterRetry);

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !retryModal.classList.contains('hidden')) {
    resumeAfterRetry();
  }
});

btnReiniciarJuego.addEventListener('click', initGame);

initGame();

(async () => {
  try {
    const meRes = await apiRequest('/api/auth/me');
    const user = meRes?.data?.user;
    if (!user || user.rol !== 'REPRESENTANTE') {
      return;
    }
    const hijosRes = await apiRequest('/api/familia/hijos');
    const hijos = hijosRes?.data?.hijos || [];
    if (hijos.length === 0) {
      return;
    }
    const urlParams = new URLSearchParams(window.location.search);
    const paramId = urlParams.get('alumnoId');
    const alumno = hijos.find((h) => String(h.id) === String(paramId)) || hijos[0];
    activeAlumnoId = alumno.id;
  } catch {
    // Modo vista previa sin sesión representante activa
  }
})();

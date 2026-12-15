import { showBanner, hideBanner } from '../ui.js';

const cells = Array.from(document.querySelectorAll('.otp-cell'));
const form = document.getElementById('vinculacionForm');
const feedback = document.getElementById('vinculacionFeedback');

cells.forEach((cell, idx) => {
  cell.addEventListener('input', () => {
    const cleaned = cell.value.toUpperCase().replace(/[^A-Z0-9]/g, '');
    cell.value = cleaned.slice(0, 1);
    cells.forEach((c) => c.classList.remove('is-invalid'));
    if (cell.value && idx < cells.length - 1) {
      cells[idx + 1].focus();
    }
  });

  cell.addEventListener('paste', (event) => {
    event.preventDefault();
    const pasted = (event.clipboardData || window.clipboardData)
      .getData('text')
      .toUpperCase()
      .replace(/[^A-Z0-9]/g, '');

    if (!pasted) {
      return;
    }

    pasted
      .slice(0, cells.length - idx)
      .split('')
      .forEach((char, offset) => {
        cells[idx + offset].value = char;
        cells[idx + offset].classList.remove('is-invalid');
      });

    const nextIdx = Math.min(idx + pasted.length, cells.length - 1);
    cells[nextIdx].focus();
  });

  cell.addEventListener('keydown', (event) => {
    if (event.key === 'Backspace' && !cell.value && idx > 0) {
      cells[idx - 1].focus();
    } else if (event.key === 'ArrowLeft' && idx > 0) {
      event.preventDefault();
      cells[idx - 1].focus();
    } else if (event.key === 'ArrowRight' && idx < cells.length - 1) {
      event.preventDefault();
      cells[idx + 1].focus();
    }
  });
});

form.addEventListener('submit', (event) => {
  event.preventDefault();
  hideBanner(feedback);
  const code = cells.map((c) => c.value.trim()).join('');

  if (!/^[A-Z0-9]{8}$/.test(code)) {
    cells.forEach((c) => {
      if (!/^[A-Z0-9]$/.test(c.value.trim())) {
        c.classList.add('is-invalid');
      }
    });
    showBanner(
      feedback,
      'error',
      'No pudimos validar el código. Ingresa los 8 caracteres alfanuméricos sin espacios.'
    );
    return;
  }

  cells.forEach((c) => c.classList.remove('is-invalid'));
  showBanner(
    feedback,
    'info',
    'En esta Etapa 2, la generación y validación de códigos opera desde el Módulo Docente; el flujo completo de registro de representantes se completará en la siguiente etapa.'
  );
});

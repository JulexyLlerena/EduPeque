const misionModal = document.getElementById('misionModal');
const btnAbrirMision = document.getElementById('btnAbrirMision');
const btnAceptarMision = document.getElementById('btnAceptarMision');
const btnCerrarMision = document.getElementById('btnCerrarMision');

function closeMisionModal() {
  misionModal.classList.add('hidden');
}

btnAbrirMision.addEventListener('click', () => {
  misionModal.classList.remove('hidden');
});

[btnAceptarMision, btnCerrarMision].forEach((btn) => {
  btn.addEventListener('click', closeMisionModal);
});

misionModal.addEventListener('click', (event) => {
  if (event.target === misionModal) {
    closeMisionModal();
  }
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !misionModal.classList.contains('hidden')) {
    closeMisionModal();
  }
});

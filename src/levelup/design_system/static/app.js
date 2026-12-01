document.addEventListener('submit', (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement) || form.method.toLowerCase() !== 'post') return;
  const buttons = form.querySelectorAll('button[type="submit"], button:not([type])');
  buttons.forEach((btn) => {
    btn.disabled = true;
    btn.dataset.originalText = btn.textContent || '';
    btn.textContent = 'Processando...';
  });
});

document.addEventListener('click', (event) => {
  const opener = event.target.closest('[data-open-dialog]');
  if (opener) {
    const dlg = document.getElementById(opener.dataset.openDialog);
    if (dlg instanceof HTMLDialogElement) dlg.showModal();
  }
  const closer = event.target.closest('[data-close-dialog]');
  if (closer) {
    const dlg = closer.closest('dialog');
    if (dlg instanceof HTMLDialogElement) dlg.close();
  }
});

let draggedDealId = null;
document.addEventListener('dragstart', (event) => {
  const card = event.target.closest('.deal-card[data-deal-id]');
  if (!card) return;
  draggedDealId = card.dataset.dealId;
});
document.addEventListener('dragover', (event) => {
  const lane = event.target.closest('.lane[data-stage-id]');
  if (!lane || !draggedDealId) return;
  event.preventDefault();
  lane.classList.add('drag-over');
});
document.addEventListener('dragleave', (event) => {
  const lane = event.target.closest('.lane[data-stage-id]');
  if (lane) lane.classList.remove('drag-over');
});
document.addEventListener('drop', (event) => {
  const lane = event.target.closest('.lane[data-stage-id]');
  if (!lane || !draggedDealId) return;
  event.preventDefault();
  lane.classList.remove('drag-over');
  const form = document.querySelector(`form[data-deal-move-form="${draggedDealId}"]`);
  if (form instanceof HTMLFormElement) {
    const select = form.querySelector('select[name="stage_id"]');
    if (select) {
      select.value = lane.dataset.stageId;
      form.requestSubmit();
    }
  }
  draggedDealId = null;
});

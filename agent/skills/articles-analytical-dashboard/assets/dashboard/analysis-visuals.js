/* Progressive enhancement: without JS every detail and chart remains readable. */
(() => {
  const nodes = [...document.querySelectorAll('.architecture-node')];
  const details = [...document.querySelectorAll('.architecture-detail')];
  details.forEach(detail => { detail.hidden = true; });
  nodes.forEach(node => {
    node.addEventListener('click', () => {
      const expand = node.getAttribute('aria-expanded') !== 'true';
      nodes.forEach(other => other.setAttribute('aria-expanded', 'false'));
      details.forEach(detail => { detail.hidden = true; });
      if (expand) {
        node.setAttribute('aria-expanded', 'true');
        const detail = document.getElementById(node.getAttribute('aria-controls'));
        detail.hidden = false;
        detail.scrollIntoView({block: 'nearest', behavior: 'instant'});
      }
    });
    node.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        node.setAttribute('aria-expanded', 'false');
        document.getElementById(node.getAttribute('aria-controls')).hidden = true;
      }
    });
  });
  const picker = document.getElementById('chart-choice');
  if (!picker) return;
  const charts = [...document.querySelectorAll('.metric-chart')];
  const showCharts = () => charts.forEach((chart, index) => {
    chart.hidden = picker.value !== 'all' && picker.value !== String(index);
  });
  const translate = () => [...picker.options].forEach(option => {
    const language = document.body.dataset.lang;
    option.textContent = language === 'fa' ? option.dataset.fa : language === 'both' ? `${option.dataset.en} / ${option.dataset.fa}` : option.dataset.en;
  });
  picker.closest('.chart-picker').hidden = false;
  picker.value = '0';
  picker.addEventListener('change', showCharts);
  new MutationObserver(translate).observe(document.body, {attributes:true, attributeFilter:['data-lang']});
  translate();
  showCharts();
})();

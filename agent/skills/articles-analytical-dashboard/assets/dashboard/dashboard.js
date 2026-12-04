const language = document.getElementById('language');
const languageKey = 'articles-dashboard-language:' + new URL('.', location.href).href;
function setLanguage(value) {
  if (!['en', 'fa', 'both'].includes(value)) return;
  document.body.dataset.lang = value;
  document.documentElement.lang = value === 'fa' ? 'fa' : 'en';
  language.value = value;
  try { localStorage.setItem(languageKey, value); } catch (_) {}
}
try { setLanguage(localStorage.getItem(languageKey) || document.body.dataset.lang); }
catch (_) { setLanguage(document.body.dataset.lang); }
language.addEventListener('change', event => setLanguage(event.target.value));
const search = document.getElementById('search');
const category = document.getElementById('category');
function filterArticles() {
  const query = search.value.toLocaleLowerCase().trim();
  document.querySelectorAll('[data-search]').forEach(card => {
    card.hidden = !card.dataset.search.includes(query) || Boolean(category.value && card.dataset.category !== category.value);
  });
}
search?.addEventListener('input', filterArticles);
category?.addEventListener('change', filterArticles);

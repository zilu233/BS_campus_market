export function createSearchBar({ placeholder = '搜索商品、分类或地点...', onSearch }) {
  const form = document.createElement('form');
  form.className = 'search card';
  form.innerHTML = `
    <input class="input search-input" name="q" placeholder="${placeholder}" aria-label="搜索" />
    <button class="btn" type="submit">搜索</button>
  `;

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const value = form.q.value.trim();
    onSearch?.(value);
  });

  return form;
}

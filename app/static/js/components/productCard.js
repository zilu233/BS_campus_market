export function createProductCard(product) {
  const card = document.createElement('article');
  card.className = 'card product fade-in';
  card.innerHTML = `
    <img src="${product.image}" alt="${product.title}" loading="lazy" />
    <div class="badge">${product.condition}</div>
    <div class="title">${product.title}</div>
    <div class="price">¥ ${Number(product.price).toLocaleString('zh-CN')}</div>
    <div class="meta">
      <span>${product.category}</span>
      <span>·</span>
      <span>${product.location}</span>
    </div>
    <div class="tags">${(product.tags || []).map((t) => `<span class="tag">${t}</span>`).join('')}</div>
  `;
  return card;
}

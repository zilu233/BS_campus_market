const categories = ['全部', '数码', '运动', '家具', '学习'];
const conditions = ['全部', '九九新', '九五新', '九成新', '八五新', '八成新', '良好'];
const sorts = [
  { label: '默认排序', value: 'default' },
  { label: '价格从低到高', value: 'price-asc' },
  { label: '价格从高到低', value: 'price-desc' },
];

export function createFilters(onChange) {
  const wrapper = document.createElement('div');
  wrapper.className = 'filters';
  wrapper.innerHTML = `
    <div class="filter-group">
      <label class="muted">分类</label>
      <select class="select" name="category">
        ${categories.map((c) => `<option value="${c}">${c}</option>`).join('')}
      </select>
    </div>
    <div class="filter-group">
      <label class="muted">成色</label>
      <select class="select" name="condition">
        ${conditions.map((c) => `<option value="${c}">${c}</option>`).join('')}
      </select>
    </div>
    <div class="filter-group">
      <label class="muted">排序</label>
      <select class="select" name="sort">
        ${sorts.map((s) => `<option value="${s.value}">${s.label}</option>`).join('')}
      </select>
    </div>
    <div class="filter-group">
      <label class="muted">价格区间</label>
      <div style="display:flex; gap:8px;">
        <input class="input" name="min" type="number" placeholder="最低" />
        <input class="input" name="max" type="number" placeholder="最高" />
      </div>
    </div>
  `;

  const emit = () => {
    const category = wrapper.querySelector('[name=category]').value;
    const condition = wrapper.querySelector('[name=condition]').value;
    const sort = wrapper.querySelector('[name=sort]').value;
    const min = wrapper.querySelector('[name=min]').value;
    const max = wrapper.querySelector('[name=max]').value;
    onChange?.({ category, condition, sort, min, max });
  };

  wrapper.addEventListener('change', emit);
  wrapper.querySelectorAll('input').forEach((input) => input.addEventListener('keyup', emit));

  return wrapper;
}

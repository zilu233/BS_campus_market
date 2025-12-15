import { renderNavbar } from './components/navbar.js';
import { createSearchBar } from './components/searchBar.js';
import { createFilters } from './components/filters.js';
import { createProductCard } from './components/productCard.js';
import { mockProducts } from './data/mock-data.js';

const fallbackImage = 'https://images.unsplash.com/photo-1545239351-1141bd82e8a6?auto=format&fit=crop&w=800&q=80';

const parseJSON = (id) => {
	const el = document.getElementById(id);
	if (!el) return [];
	try {
		return JSON.parse(el.textContent || '[]');
	} catch (err) {
		console.warn('JSON parse failed', err);
		return [];
	}
};

const normalizeItem = (item) => ({
	id: item.id,
	title: item.title,
	price: Number(item.price) || 0,
	category: item.category || '未分类',
	condition: item.condition || '九成新',
	location: item.location || '当面交易',
	image: item.image_file ? `/static/uploads/${item.image_file}` : item.img || item.image || fallbackImage,
	tags: item.tags || [],
	views: item.views || 0,
	created: item.created || item.timestamp || '',
});

function filterItems(items, { search, category, condition, min, max, sort }) {
	let result = [...items];
	if (search) {
		const q = search.toLowerCase();
		result = result.filter((i) =>
			[i.title, i.category, i.location, (i.tags || []).join(' ')].some((v) =>
				(v || '').toLowerCase().includes(q)
			)
		);
	}
	if (category && category !== '全部') {
		result = result.filter((i) => (i.category || '').includes(category));
	}
	if (condition && condition !== '全部') {
		result = result.filter((i) => (i.condition || '').includes(condition));
	}
	const minNum = min ? Number(min) : null;
	const maxNum = max ? Number(max) : null;
	if (minNum !== null) result = result.filter((i) => i.price >= minNum);
	if (maxNum !== null) result = result.filter((i) => i.price <= maxNum);

	if (sort === 'price-asc') result.sort((a, b) => a.price - b.price);
	else if (sort === 'price-desc') result.sort((a, b) => b.price - a.price);
	else result.sort((a, b) => (b.created || '').localeCompare(a.created || ''));

	return result;
}

function renderGrid(mount, items) {
	if (!mount) return;
	mount.replaceChildren(...items.map(createProductCard));
}

function setupHome(items) {
	const home = document.getElementById('home-page');
	if (!home) return;

	const state = {
		search: '',
		category: '全部',
		condition: '全部',
		min: '',
		max: '',
		sort: 'default',
	};

	const searchMount = document.getElementById('search-bar');
	const filtersMount = document.getElementById('filters');
	const gridMount = document.getElementById('product-grid');

	if (searchMount) {
		const searchBar = createSearchBar({
			onSearch: (q) => {
				state.search = q;
				renderGrid(gridMount, filterItems(items, state));
			},
		});
		searchMount.replaceChildren(searchBar);
	}

	if (filtersMount) {
		const filters = createFilters((payload) => {
			Object.assign(state, payload);
			renderGrid(gridMount, filterItems(items, state));
		});
		filtersMount.replaceChildren(filters);
	}

	renderGrid(gridMount, filterItems(items, state));
}

function setupDetail(allItems) {
	const detailGrid = document.getElementById('detail-reco');
	const page = document.getElementById('detail-page');
	if (!detailGrid || !page) return;

	const current = parseJSON('items-json')[0];
	const base = current ? normalizeItem(current) : null;
	if (!base) return;

	const recom = allItems
		.filter((i) => i.id !== base.id && i.category === base.category)
		.slice(0, 4);
	renderGrid(detailGrid, recom.length ? recom : allItems.slice(0, 4));
}

function setupNavbar() {
	const ctx = parseJSON('nav-context');
	const mount = document.getElementById('navbar');
	if (!ctx || !mount) return;
	renderNavbar(mount, ctx);
}

function bootstrap() {
	setupNavbar();

	const serverItems = parseJSON('items-json').map(normalizeItem);
	const items = serverItems.length ? serverItems : mockProducts.map(normalizeItem);

	setupHome(items);
	setupDetail(items);
}

document.addEventListener('DOMContentLoaded', bootstrap);

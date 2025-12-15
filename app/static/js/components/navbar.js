export function renderNavbar(target, ctx) {
  if (!target) return;
  const nav = document.createElement('nav');
  nav.className = 'navbar card';

  const links = [];
  links.push({ label: '首页', href: ctx.urls.home });
  if (ctx.authenticated) {
    links.push({ label: '发布', href: ctx.urls.publish });
    links.push({ label: '我的', href: ctx.urls.mine });
    links.push({ label: '退出', href: ctx.urls.logout });
  } else {
    links.push({ label: '登录', href: ctx.urls.login });
    links.push({ label: '注册', href: ctx.urls.register });
  }

  nav.innerHTML = `
    <div class="nav-brand">
      <span aria-hidden="true">🛒</span>
      <span>校园集市</span>
    </div>
    <div class="nav-links">
      ${links.map((l) => `<a href="${l.href}">${l.label}</a>`).join('')}
    </div>
  `;

  target.replaceChildren(nav);
}

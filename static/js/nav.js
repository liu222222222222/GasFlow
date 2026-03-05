/* nav.js - 统一按钮（无绿色） */
function buildNav(active) {
  const opCode = localStorage.getItem('opCode');
  const userInfo = JSON.parse(localStorage.getItem('userInfo') || '{}');
  const isAdmin = opCode === 'admin' || userInfo.admin_role === 'master' || userInfo.admin_role === 'admin';
  const nav = document.createElement('footer');
  
  nav.innerHTML = `
    <button onclick="location.href='scan.html'" class="${active === 'scan' ? 'active' : ''}">现场抄表</button>
    <button onclick="location.href='query.html'" class="${active === 'query' ? 'active' : ''}">定位查询</button>
    <button onclick="location.href='/system_query.html'" class="${active === 'sys' ? 'active' : ''}">系统查询</button>
    <button onclick="location.href='today.html'" class="${active === 'today' ? 'active' : ''}">今日完成</button>
    ${isAdmin?`<button onclick="location.href='admin.html'" class="${active==='admin'?'active':''}">管理员</button>`:''}
    ${isAdmin?`<button onclick="location.href='dashboard.html'" class="${active==='dashboard'?'active':''}">数据看板</button>`:''}
  `;
  document.body.appendChild(nav);
}

/* nav.js 最底部追加：百度统计 */
var _hmt = _hmt || [];
(function() {
  var hm = document.createElement("script");
  hm.src = "https://hm.baidu.com/hm.js?0d032370d1abe867ef35e0fcdda8a655";
  var s = document.getElementsByTagName("script")[0];
  s.parentNode.insertBefore(hm, s);
})();

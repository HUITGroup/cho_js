const API = 'http://localhost:8000';

let currentUser = null;   // { id, username } | null
let activeHashtag = null; // string | null

// ---------------------------------------------------------------------------
// API ラッパー
// ---------------------------------------------------------------------------

async function request(method, path, body = null) {
  const opts = { method, credentials: 'include' };
  if (body !== null) {
    opts.headers = { 'Content-Type': 'application/json' };
    opts.body = JSON.stringify(body);
  }
  try {
    const res = await fetch(API + path, opts);
    if (res.status === 204) return null;
    return await res.json();
  } catch (e) {
    console.error(method, path, e);
    return null;
  }
}

// ---------------------------------------------------------------------------
// 初期化
// ---------------------------------------------------------------------------

async function init() {
  const me = await request('GET', '/api/auth/me');
  if (me?.id) currentUser = me;
  renderAuth();
  await Promise.all([loadTimeline(), loadHashtagList()]);
}

// ---------------------------------------------------------------------------
// 認証
// ---------------------------------------------------------------------------

async function login() {
  const username = $('login-input').value.trim();
  if (!username) return;
  const data = await request('POST', '/api/auth/login', { username });
  if (data?.id) {
    currentUser = data;
    renderAuth();
    loadTimeline();
  }
}

async function logout() {
  await request('POST', '/api/auth/logout');
  currentUser = null;
  renderAuth();
  loadTimeline();
}

function renderAuth() {
  $('login-section').hidden  = !!currentUser;
  $('user-section').hidden   = !currentUser;
  $('post-form').hidden      = !currentUser;
  if (currentUser) {
    $('current-user').textContent = '@' + currentUser.username;
  }
}

// ---------------------------------------------------------------------------
// タイムライン
// ---------------------------------------------------------------------------

async function loadTimeline() {
  const qs = activeHashtag ? `?hashtag=${encodeURIComponent(activeHashtag)}` : '';
  const posts = await request('GET', '/api/posts' + qs);
  const tl = $('timeline');
  tl.replaceChildren();
  if (!posts?.length) {
    tl.textContent = '投稿がありません';
    return;
  }
  for (const post of posts) tl.appendChild(makePostEl(post));
}

// ---------------------------------------------------------------------------
// 投稿作成
// ---------------------------------------------------------------------------

async function submitPost() {
  const body = $('post-body').value.trim() || null;
  const file  = $('post-image').files[0] ?? null;
  if (!body && !file) { alert('本文または画像を入力してください'); return; }

  const image_base64 = file ? await readDataURL(file) : null;
  const hashtags = body ? [...body.matchAll(/#(\w+)/g)].map(m => m[1]) : [];

  const data = await request('POST', '/api/posts', { body, image_base64, hashtags });
  if (data?.id) {
    $('post-body').value = '';
    $('post-image').value = '';
    await Promise.all([loadTimeline(), loadHashtagList()]);
  }
}

function readDataURL(file) {
  return new Promise(resolve => {
    const r = new FileReader();
    r.onload = e => resolve(e.target.result);
    r.readAsDataURL(file);
  });
}

// ---------------------------------------------------------------------------
// いいね / リポスト / 削除
// ---------------------------------------------------------------------------

async function toggleLike(postId, liked) {
  if (!currentUser) { alert('ログインが必要です'); return; }
  const method = liked ? 'DELETE' : 'POST';
  await request(method, `/api/posts/${postId}/like`);
  loadTimeline();
}

async function doRepost(postId) {
  if (!currentUser) { alert('ログインが必要です'); return; }
  await request('POST', `/api/posts/${postId}/repost`);
  loadTimeline();
}

async function doDelete(postId) {
  if (!confirm('この投稿を削除しますか？')) return;
  await request('DELETE', `/api/posts/${postId}`);
  loadTimeline();
}

// ---------------------------------------------------------------------------
// ハッシュタグ
// ---------------------------------------------------------------------------

async function loadHashtagList() {
  const tags = await request('GET', '/api/hashtags');
  const list = $('hashtag-list');
  list.replaceChildren();
  for (const tag of (tags ?? [])) {
    const li = el('li', {}, '#' + tag);
    li.onclick = () => { activeHashtag = tag; $('search-input').value = tag; loadTimeline(); };
    list.appendChild(li);
  }
}

function doSearch() {
  activeHashtag = $('search-input').value.replace(/^#/, '').trim() || null;
  loadTimeline();
}

function clearSearch() {
  activeHashtag = null;
  $('search-input').value = '';
  loadTimeline();
}

// ---------------------------------------------------------------------------
// 投稿要素の生成
// ---------------------------------------------------------------------------

function makePostEl(post) {
  const isRepost = post.repost_of !== null;
  const content  = isRepost ? post.repost_of : post;   // 表示する本文・画像の元

  const children = [];

  // リポスト表示
  if (isRepost) {
    children.push(el('div', { className: 'repost-label' }, `🔁 ${post.username} がリポスト`));
  }

  // ヘッダー（投稿者名 + 日付）
  children.push(
    el('div', { className: 'post-header' },
      el('span', { className: 'post-username' }, `@${content.username}`),
      el('span', { className: 'post-date'     }, formatDate(post.created_at)),
    )
  );

  // 本文
  if (content.body) {
    children.push(el('div', { className: 'post-body' }, content.body));
  }

  // 画像
  if (content.image_base64) {
    const img = el('img', { src: content.image_base64, alt: '投稿画像' });
    children.push(el('div', { className: 'post-image' }, img));
  }

  // アクションバー
  const likeBtn = el('button', {
    className: 'like-btn' + (post.liked_by_me ? ' liked' : ''),
    title: post.liked_by_me ? 'いいね取り消し' : 'いいね',
  }, `♡ ${post.like_count}`);
  likeBtn.onclick = () => toggleLike(post.id, post.liked_by_me);

  const repostBtn = el('button', { className: 'action-btn', title: 'リポスト' }, '🔁');
  repostBtn.onclick = () => doRepost(post.id);

  const actions = el('div', { className: 'post-actions' }, likeBtn, repostBtn);

  if (currentUser && post.user_id === currentUser.id) {
    const delBtn = el('button', { className: 'action-btn delete-btn' }, '削除');
    delBtn.onclick = () => doDelete(post.id);
    actions.appendChild(delBtn);
  }

  children.push(actions);

  return el('article', { className: 'post' }, ...children);
}

// ---------------------------------------------------------------------------
// DOM ヘルパー
// ---------------------------------------------------------------------------

function $(id) { return document.getElementById(id); }

function el(tag, props = {}, ...children) {
  const e = document.createElement(tag);
  Object.assign(e, props);
  for (const c of children) {
    if (c == null) continue;
    e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
  }
  return e;
}

function formatDate(str) {
  const d = new Date(str);
  return `${d.getMonth() + 1}/${d.getDate()}`;
}

// ---------------------------------------------------------------------------
// イベント登録
// ---------------------------------------------------------------------------

document.addEventListener('DOMContentLoaded', () => {
  $('login-btn').onclick  = login;
  $('logout-btn').onclick = logout;
  $('refresh-btn').onclick = loadTimeline;
  $('post-btn').onclick   = submitPost;
  $('search-btn').onclick = doSearch;
  $('clear-btn').onclick  = clearSearch;

  $('login-input').addEventListener('keydown',  e => e.key === 'Enter' && login());
  $('search-input').addEventListener('keydown', e => e.key === 'Enter' && doSearch());

  init();
});

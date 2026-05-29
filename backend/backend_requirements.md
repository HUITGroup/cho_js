# オレオレSNS バックエンドAPI 要件定義書

> HUIT サークル活動用 / 学習目的プロジェクト

---

## 1. プロジェクト概要

JavaScript によるフロントエンド実装の学習を目的とした、シンプルな SNS アプリケーションのバックエンド API。フロントエンド班はこの API を叩くだけでよい状態にする。

---

## 2. 技術スタック（提案）

| 項目 | 選択肢 | 備考 |
|------|--------|------|
| ランタイム | Python (FastAPI) | |
| DB | PostgreSQL | |
| セッション管理 | サーバーサイドセッション | パスワードなし |
| 画像保存 | DB の TEXT カラム（Base64） | 学習目的割り切り |
| CORS | 全許可 (`*`) | ローカル開発前提 |

---

## 3. データモデル

### 3.1 users テーブル

| カラム | 型 | 説明 |
|--------|----|------|
| `id` | INTEGER PK AUTOINCREMENT | ユーザーID |
| `username` | TEXT UNIQUE NOT NULL | ユーザー名（ログイン識別子） |
| `created_at` | DATETIME | 作成日時 |

### 3.2 posts テーブル

| カラム | 型 | 説明 |
|--------|----|------|
| `id` | INTEGER PK AUTOINCREMENT | 投稿ID |
| `user_id` | INTEGER FK → users | 投稿者 |
| `body` | TEXT | 本文（NULL 可：画像のみ投稿を許容） |
| `image_base64` | TEXT | 画像データ（Base64、NULL 可） |
| `repost_of` | INTEGER FK → posts | リポスト元投稿ID（NULL = 通常投稿） |
| `created_at` | DATETIME | 投稿日時 |

### 3.3 likes テーブル

| カラム | 型 | 説明 |
|--------|----|------|
| `id` | INTEGER PK AUTOINCREMENT | いいねID |
| `user_id` | INTEGER FK → users | いいねしたユーザー |
| `post_id` | INTEGER FK → posts | 対象投稿 |
| `created_at` | DATETIME | いいね日時 |

制約：`UNIQUE(user_id, post_id)` — 同一ユーザーの二重いいねを防ぐ

### 3.4 hashtags テーブル

| カラム | 型 | 説明 |
|--------|----|------|
| `id` | INTEGER PK AUTOINCREMENT | ハッシュタグID |
| `name` | TEXT UNIQUE NOT NULL | タグ名（`#` なし、例: `cat`） |

### 3.5 post_hashtags テーブル（中間テーブル）

| カラム | 型 | 説明 |
|--------|----|------|
| `post_id` | INTEGER FK → posts | 投稿ID |
| `hashtag_id` | INTEGER FK → hashtags | ハッシュタグID |

制約：`PRIMARY KEY(post_id, hashtag_id)`

---

## 4. API エンドポイント一覧

### 4.1 認証 / セッション

#### `POST /api/auth/login`
ユーザー名のみでログイン。存在しない場合は自動登録（新規作成）。

**リクエスト**
```json
{ "username": "misaizu" }
```

**レスポンス 200**
```json
{
  "id": 1,
  "username": "misaizu"
}
```

サーバーサイドでセッションを生成し、`Set-Cookie` ヘッダーでセッションIDを返す。

---

#### `POST /api/auth/logout`
セッションを破棄。

**レスポンス 200**
```json
{ "message": "Logged out" }
```

---

#### `GET /api/auth/me`
現在ログイン中のユーザー情報を返す。

**レスポンス 200**
```json
{ "id": 1, "username": "misaizu" }
```

**レスポンス 401**（未ログイン）
```json
{ "error": "Unauthorized" }
```

---

### 4.2 投稿

#### `POST /api/posts`
新規投稿を作成する。認証必須。

**リクエスト**
```json
{
  "body": "今日のご飯 #food #sapporo",
  "image_base64": "data:image/jpeg;base64,/9j/4AAQ...",
  "hashtags": ["food", "sapporo"]
}
```

- `body` と `image_base64` は両方 NULL 不可ではないが、**少なくとも一方は必須**
- `hashtags` は配列（`#` なし）。空配列 `[]` も許容
- ハッシュタグは `hashtags` テーブルに upsert し、`post_hashtags` に紐づける

**レスポンス 201**
```json
{
  "id": 42,
  "user_id": 1,
  "username": "misaizu",
  "body": "今日のご飯 #food #sapporo",
  "image_base64": "data:image/jpeg;base64,...",
  "hashtags": ["food", "sapporo"],
  "like_count": 0,
  "liked_by_me": false,
  "repost_of": null,
  "created_at": "2026-05-29T12:00:00Z"
}
```

---

#### `GET /api/posts`
全投稿を新着順で返す。認証不要。

クエリパラメータ（オプション）：
- `hashtag=food` — 指定タグの投稿のみ絞り込み

**レスポンス 200**
```json
[
  {
    "id": 42,
    "user_id": 1,
    "username": "misaizu",
    "body": "今日のご飯 #food #sapporo",
    "image_base64": "data:image/jpeg;base64,...",
    "hashtags": ["food", "sapporo"],
    "like_count": 3,
    "liked_by_me": true,
    "repost_of": null,
    "created_at": "2026-05-29T12:00:00Z"
  },
  ...
]
```

- `liked_by_me` はログイン中の場合のみ正確な値を返す（未ログインは常に `false`）

---

#### `DELETE /api/posts/:id`
投稿を削除する。認証必須・自分の投稿のみ。

**レスポンス 200**
```json
{ "message": "Deleted" }
```

**レスポンス 403**
```json
{ "error": "Forbidden" }
```

---

### 4.3 いいね

#### `POST /api/posts/:id/like`
投稿にいいねする。認証必須。既にいいね済みの場合は 409。

**レスポンス 200**
```json
{ "like_count": 4 }
```

**レスポンス 409**（重複）
```json
{ "error": "Already liked" }
```

---

#### `DELETE /api/posts/:id/like`
いいねを取り消す。認証必須。

**レスポンス 200**
```json
{ "like_count": 3 }
```

---

### 4.4 リポスト

#### `POST /api/posts/:id/repost`
指定投稿をリポストする。認証必須。

内部的には `posts` テーブルに `repost_of = :id` の新規レコードを INSERT する。
自分の投稿のリポスト、自己リポストの禁止などは今回は考慮しない。

**レスポンス 201**
```json
{
  "id": 55,
  "user_id": 1,
  "username": "misaizu",
  "body": null,
  "image_base64": null,
  "hashtags": [],
  "like_count": 0,
  "liked_by_me": false,
  "repost_of": {
    "id": 42,
    "username": "other_user",
    "body": "元の投稿テキスト",
    "image_base64": "...",
    "created_at": "2026-05-28T09:00:00Z"
  },
  "created_at": "2026-05-29T13:00:00Z"
}
```

---

### 4.5 ハッシュタグ

#### `GET /api/hashtags`
存在するハッシュタグ一覧を返す（サジェスト用）。

**レスポンス 200**
```json
["food", "sapporo", "cat", "tech"]
```

---

## 5. 共通仕様

### 5.1 エラーレスポンス形式

全エラーは以下の形式で返す：

```json
{ "error": "エラーメッセージ" }
```

| ステータス | 意味 |
|-----------|------|
| 400 | バリデーションエラー |
| 401 | 未認証 |
| 403 | 権限なし |
| 404 | リソース未存在 |
| 409 | 競合（重複いいねなど） |
| 500 | サーバーエラー |

### 5.2 認証ガード

以下のエンドポイントは未ログイン時に 401 を返す：

- `POST /api/posts`
- `DELETE /api/posts/:id`
- `POST /api/posts/:id/like`
- `DELETE /api/posts/:id/like`
- `POST /api/posts/:id/repost`

### 5.3 CORS

ローカル開発用に全オリジン許可 + `credentials: true`（セッションCookieを通すため必須）。

```
Access-Control-Allow-Origin: http://localhost:3000   ← フロントのオリジンを明示
Access-Control-Allow-Credentials: true
```

> `credentials: true` の場合、`Allow-Origin: *` は使えないため、フロントのオリジンを明示的に指定すること。

---

## 6. 今回スコープ外（拡張候補）

以下は今回は実装しない：

- フォロー / フォロワー機能
- コメント・返信
- 通知
- ページネーション（全件返し）
- 画像の外部ストレージ（S3等）
- パスワード認証 / JWT
- レートリミット

---

## 7. フロントエンド担当者向けメモ

- セッション Cookie を使うため、`fetch` 時は必ず `credentials: 'include'` を指定すること
- 画像は `<input type="file">` で受け取り、`FileReader.readAsDataURL()` で Base64 変換して `image_base64` に渡す
- `GET /api/posts` に `?hashtag=タグ名` をつけるとタグ絞り込みができる
- リポスト投稿は `repost_of` が `null` でないことで判定できる

# Google SEO MCP Server

Google SEO ツールを提供する MCP サーバー。

## 提供ツール

| ツール | 説明 | 認証 |
|--------|------|------|
| `search_analytics` | Search Console 検索パフォーマンスデータ取得 | OAuth |
| `list_sites` | Search Console 登録サイト一覧 | OAuth |
| `list_sitemaps` | サイトマップ一覧 | OAuth |
| `inspect_url` | URL検査 | OAuth |
| `pagespeed_insights` | PageSpeed Insights 分析 | API Key |
| `request_indexing` | インデックス登録リクエスト | OAuth |
| `get_indexing_status` | インデックス状態確認 | OAuth |
| `knowledge_graph_search` | Knowledge Graph 検索 | API Key |
| `google_trends` | Google トレンドデータ取得 | なし |
| `google_trends_related_topics` | 関連トピック取得 | なし |
| `google_suggest` | Google サジェスト取得 | なし |

## セットアップ

### 1. 依存関係インストール

```bash
pip install uv
uv venv
uv pip install --only-binary :all: "cryptography>=46.0.0"
uv pip install "mcp[cli]>=1.3.0" "google-api-python-client>=2.163.0" "google-auth>=2.38.0" "google-auth-oauthlib>=1.2.1" "pytrends>=4.9.2" "requests"
```

### 2. Google Cloud プロジェクト設定

1. [Google Cloud Console](https://console.cloud.google.com/) で以下のAPIを有効化:
   - Google Search Console API
   - PageSpeed Insights API
   - Web Search Indexing API
   - Knowledge Graph Search API

2. OAuth認証情報を作成 → JSONダウンロード → `client_secrets.json` として配置

3. APIキーを作成 → コピー

### 3. MCP サーバー登録

```bash
# Claude Code
claude mcp add seo -e GOOGLE_API_KEY=AIza... -- "/path/to/.venv/Scripts/python.exe" "/path/to/server.py"
```

### 4. 初回認証

初回実行時にブラウザが開き OAuth 認証を求められます。許可すると `token.json` が保存されます。

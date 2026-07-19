from mcp.server.fastmcp import FastMCP
import sqlite3
import json

# サーバーの初期化
mcp = FastMCP("audit-findings-server")

# データベースファイルの場所
DB_PATH = "sample.db"

# 許可するステータス値（ガードレール①: ホワイトリスト）
ALLOWED_STATUS = {"Open", "Closed"}


# ツール1: 全指摘を一覧する（読み取り）
@mcp.tool()
def list_findings() -> list:
    """監査指摘を全件取得する"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM audit_findings").fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ツール2: 状態で絞り込む（読み取り）
@mcp.tool()
def find_by_status(status: str) -> list:
    """指定した状態（Open / Closed）の監査指摘を取得する"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM audit_findings WHERE status = ?",
        (status,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ツール3: ステータスを更新する（書き込み）
@mcp.tool()
def update_finding_status(finding_id: int, new_status: str) -> dict:
    """
    監査指摘のステータスを更新する。

    【重要】これはデータベースを変更する書き込み操作です。
    実行前に必ずユーザーに確認を取ってください。
    どの指摘を、どのステータスに変更するかを明示し、
    ユーザーの明確な同意を得てから実行すること。

    Args:
        finding_id: 更新対象の指摘ID
        new_status: 新しいステータス（"Open" または "Closed" のみ）

    Returns:
        成功時: 更新後の指摘情報
        失敗時: error キーを含む辞書
    """
    # ガードレール①: 入力値の検証（許可された値以外は拒否）
    if new_status not in ALLOWED_STATUS:
        return {
            "error": f"無効なステータスです: '{new_status}'。"
                     f"許可されている値: {sorted(ALLOWED_STATUS)}"
        }

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    # ガードレール②: 存在確認（更新前に対象が実在するか確認）
    existing = conn.execute(
        "SELECT * FROM audit_findings WHERE id = ?",
        (finding_id,)
    ).fetchone()

    if existing is None:
        conn.close()
        return {"error": f"ID {finding_id} の監査指摘は存在しません"}

    # 更新を実行
    conn.execute(
        "UPDATE audit_findings SET status = ? WHERE id = ?",
        (new_status, finding_id)
    )
    conn.commit()

    # 更新後の状態を取得して返す
    updated = conn.execute(
        "SELECT * FROM audit_findings WHERE id = ?",
        (finding_id,)
    ).fetchone()
    conn.close()

    return {
        "message": f"ID {finding_id} のステータスを '{existing['status']}' から '{new_status}' に更新しました",
        "finding": dict(updated)
    }


# リソース: 全指摘データを読み取り専用で公開
@mcp.resource("audit://findings/all")
def all_findings_resource() -> str:
    """監査指摘の全件データ（JSON形式、読み取り専用）"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM audit_findings").fetchall()
    conn.close()
    return json.dumps(
        [dict(row) for row in rows],
        ensure_ascii=False,
        indent=2
    )


# プロンプト: 未対応指摘のサマリー作成手順
@mcp.prompt()
def summarize_open_findings() -> str:
    """未対応（Open）の監査指摘を集計・要約するための手順テンプレート"""
    return """以下の手順で未対応の監査指摘をまとめてください:

1. find_by_status ツールを status='Open' で呼び出してデータを取得する
2. 取得した指摘を重要度（severity）別に件数集計する
3. High の指摘については、それぞれ内容と想定されるリスクを詳述する
4. 全体としてのリスク評価コメントを3行程度で述べる
5. 対応の優先順位について提案する"""


# サーバーを起動（すべての定義より後、ファイルの最後に置く）
if __name__ == "__main__":
    mcp.run()

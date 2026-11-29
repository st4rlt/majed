"""Pages by role (docs/MAJED_contract.md): Super Admin = decisions + administration, DG = steering,
agent = own work. The server refuses the data of a page a role cannot open; the chat follows the same rule."""
import json

import pytest

from agent import tools
from app.config import REPO_ROOT
from app.enums import Role

SA, DG, AG = Role.SUPER_ADMIN, Role.ADMIN_DG, Role.AGENT_AFI
XLSX = REPO_ROOT / "docs" / "as .xlsx"

# path -> roles allowed to read it
READS = {
    "/dashboard/summary": {SA, DG},
    "/tenders": {SA, DG},
    "/deadline-rules": {SA, DG},
    "/kb/sources": {SA},
    "/kb/search?q=commission": {SA},
    "/kb/articles/51": {SA},
    "/audit": {SA},
    "/users": {SA, DG},
    "/tasks": {DG, AG},
    "/projects": {SA, DG, AG},
    "/declarations": {SA, DG, AG},
    "/alerts": {SA, DG, AG},
}


@pytest.mark.parametrize("path,allowed", READS.items())
def test_page_data_by_role(client, users, path, allowed) -> None:
    for role, u in users.items():
        code = client.get(path, headers=u["headers"]).status_code
        assert (code != 403) == (role in allowed), (path, role.value, code)


@pytest.fixture()
def imported(client, users):
    with open(XLSX, "rb") as f:
        assert client.post("/kb/import-excel", headers=users[SA]["headers"],
                           files={"file": ("as .xlsx", f)}).status_code == 200


def test_agent_alerts_are_project_alerts_only(client, users, imported) -> None:
    dg = client.get("/alerts?page_size=200", headers=users[DG]["headers"]).json()["items"]
    ag = client.get("/alerts?page_size=200", headers=users[AG]["headers"]).json()["items"]
    assert any(a["tender"] for a in dg)
    assert all(a["tender"] is None for a in ag)


def as_user(users, role):
    return tools.CURRENT_USER.set({"id": users[role]["id"], "role": role.value})


def test_chat_tools_follow_the_role(users, imported) -> None:
    offered = {t.name for t in tools.tools_for(AG.value)}
    assert not offered & tools.MANAGER_TOOLS and "project_status" in offered and "search_legal" in offered
    assert {t.name for t in tools.tools_for(DG.value)} == {t.name for t in tools.TOOLS}

    token = as_user(users, AG)
    try:  # even if the model asks for a manager tool, it is refused when it runs
        assert tools.list_tenders.invoke({}) == tools.NOT_ALLOWED
        assert tools.tender_status.invoke({"ref": "11/2026"}) == tools.NOT_ALLOWED
        assert tools.portfolio_summary.invoke({}) == tools.NOT_ALLOWED
        late = json.loads(tools.late_items.invoke({}))
        assert all(not str(x.get("ao") or "").strip() for x in late["alertes"])
        guide = json.loads(tools.purchase_guide.invoke({"need": "je veux acheter 50 PC"}))
        assert "lignes_du_plan_AFI_de_meme_nature" not in guide
    finally:
        tools.CURRENT_USER.reset(token)

    token = as_user(users, DG)
    try:
        assert tools.list_tenders.invoke({}) != tools.NOT_ALLOWED
        assert "lignes_du_plan_AFI_de_meme_nature" in json.loads(
            tools.purchase_guide.invoke({"need": "je veux acheter 50 PC"}))
    finally:
        tools.CURRENT_USER.reset(token)

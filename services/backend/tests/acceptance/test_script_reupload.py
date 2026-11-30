"""Re-uploading a list with new scripts: preview first, replace only what changed, undo, and update scripts only.

Rows match existing leads by `opendialer_lead_id` (present in this workspace's exports) or by phone. A replaced
script can be restored for the whole list; an identical one is left alone; a row without a script keeps the lead's.
With "scripts only", nothing else on a lead changes and unmatched rows are reported instead of created.
"""

from journey import get, import_leads, post


def script(version):
    return f"# Opening\nHi there, this is Alex from Example Seller. Version {version}.\n\n# Close\nWould Tuesday work?\n"


def row(name, phone, version=None, **values):
    return {"name": name, "phone": phone, **({"script": script(version)} if version else {}), **values}


FIRST = [
    row("Ann One", "+12125552001", 1),
    row("Ben Two", "+12125552002", 1),
    row("Cal Three", "+12125552003", 1),
]


def opener(ws, lead_id):
    return get(ws, f"/v1/leads/{lead_id}/packet")["script"]["sections"][0]["options"][0]["text"]


def ids(ws):
    page = get(ws, "/v1/workspace/leads", params={"q": ""})
    return {lead["name"]: lead["id"] for lead in page["items"]}


def upload(ws, rows, **flags):
    return post(
        ws,
        "/v1/leads/import",
        {"campaign_id": ws["campaign_id"], "list_name": "Re-upload", "rows": rows, **flags},
    )


SECOND = [
    row("Ann One", "+12125552001", 2),
    row("Ben Two", "+12125552002", 2),
    row("Cal Three", "+12125552003", 1),
    row("Dee Four", "+12125552004", 1),
]


def test_a_preview_counts_what_a_reupload_would_change_and_changes_nothing(workspace):
    import_leads(workspace, FIRST, list_name="Re-upload")
    before = ids(workspace)
    preview = upload(workspace, [*SECOND, row("Ann One again", "+12125552001")], preview=True)
    assert preview["preview"] is True
    assert (preview["scripts_changed"], preview["scripts_unchanged"], preview["imported"]) == (2, 1, 1)
    assert preview["scripts_kept"] == 1, "A row without a script keeps the lead's"
    assert "Version 1" in opener(workspace, before["Ann One"]), "A preview changes nothing"
    assert "Dee Four" not in ids(workspace)


def test_a_reupload_replaces_changed_scripts_and_the_list_can_be_restored(workspace):
    import_leads(workspace, FIRST, list_name="Re-upload")
    leads = ids(workspace)
    result = upload(workspace, SECOND)
    assert (result["scripts_changed"], result["scripts_unchanged"], result["imported"]) == (2, 1, 1)
    assert "Version 2" in opener(workspace, leads["Ann One"])
    assert "Version 1" in opener(workspace, leads["Cal Three"])
    assert get(workspace, f"/v1/leads/{leads['Ann One']}/packet")["preparation"]["status"] == "ready"
    restored = post(
        workspace,
        "/v1/lists/restore-scripts",
        {"campaign_id": workspace["campaign_id"], "list_name": "Re-upload"},
    )
    assert restored == {"restored": 2}
    assert "Version 1" in opener(workspace, leads["Ann One"]) and "Version 1" in opener(
        workspace, leads["Ben Two"]
    )
    again = post(
        workspace,
        "/v1/lists/restore-scripts",
        {"campaign_id": workspace["campaign_id"], "list_name": "Re-upload"},
    )
    assert again == {"restored": 0}, "One step of undo per upload"


def test_scripts_only_changes_nothing_else_and_creates_no_leads(workspace):
    import_leads(workspace, FIRST, list_name="Re-upload")
    leads = ids(workspace)
    result = upload(
        workspace,
        [row("Renamed Ann", "+12125552001", 3, company="New Company"), row("Stranger", "+12125552099", 3)],
        scripts_only=True,
    )
    assert (result["scripts_changed"], result["not_found"], result["imported"]) == (1, 1, 0)
    assert "Version 3" in opener(workspace, leads["Ann One"])
    names = ids(workspace)
    assert "Ann One" in names and "Renamed Ann" not in names and "Stranger" not in names
    lead = get(workspace, f"/v1/leads/{leads['Ann One']}/packet")["lead"]
    assert lead.get("company") != "New Company"


def test_an_export_row_matches_its_lead_by_id_even_if_the_phone_changed(workspace):
    import_leads(workspace, FIRST, list_name="Re-upload")
    leads = ids(workspace)
    result = upload(
        workspace,
        [{**row("Ann One", "+12125559999", 4), "opendialer_lead_id": leads["Ann One"]}],
        scripts_only=True,
    )
    assert (result["scripts_changed"], result["not_found"]) == (1, 0)
    packet = get(workspace, f"/v1/leads/{leads['Ann One']}/packet")
    assert "Version 4" in packet["script"]["sections"][0]["options"][0]["text"]
    assert packet["lead"]["phone"] == "+12125552001", "The lead keeps its own number"

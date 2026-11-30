import json
import pandas as pd
import streamlit as st
from pvp_utils import (
    ALL_RESOURCE_COLUMNS,
    delete_player_resource_rows,
    ensure_player_resources_table,
    load_all_player_resources_history,
)

# Arrival guard (matches your other pages)
if not st.session_state.get("arrival"):
  st.switch_page("streamlit_app.py")
  st.stop()

st.title("Leaders Admin")

if "turso_resources_ready" not in st.session_state:
  ensure_player_resources_table()
  st.session_state.turso_resources_ready = True

# --- Password Gate ---
expected_password = st.secrets.get("password_admin")
if not expected_password:
  st.error("`password_admin` is not configured in Streamlit secrets.")
  st.stop()

if "leaders_admin_authed" not in st.session_state:
  st.session_state.leaders_admin_authed = False

if not st.session_state.leaders_admin_authed:
  with st.form("leaders_admin_login"):
    entered_pw = st.text_input("Admin Password", type="password")
    submitted = st.form_submit_button("Unlock Leaders Admin")
    if submitted:
      if entered_pw == expected_password:
        st.session_state.leaders_admin_authed = True
        st.rerun()
      else:
        st.error("Incorrect password.")
  st.stop()

if st.button("Lock Admin Session"):
  st.session_state.leaders_admin_authed = False
  st.rerun()

st.divider()

# --- Load Full Turso History ---
history_df = load_all_player_resources_history()

# --- 1. Full Database Download ---
st.subheader("Export Full Turso Database (`player_resources`)")
if history_df.empty:
  st.info("No rows found in `player_resources`.")
else:
  c1, c2, c3 = st.columns(3)
  c1.metric("Total Rows", len(history_df))
  c2.metric("Unique Players", history_df["player_name"].nunique())
  c3.metric("Latest Row ID", int(history_df["id"].max()))

  csv_bytes = history_df.to_csv(index=False).encode("utf-8")
  json_bytes = json.dumps(
      history_df.to_dict(orient="records"), indent=2
  ).encode("utf-8")

  d1, d2 = st.columns(2)
  with d1:
    st.download_button(
        label="Download Full DB (CSV)",
        data=csv_bytes,
        file_name="player_resources_full.csv",
        mime="text/csv",
        use_container_width=True,
    )
  with d2:
    st.download_button(
        label="Download Full DB (JSON)",
        data=json_bytes,
        file_name="player_resources_full.json",
        mime="application/json",
        use_container_width=True,
    )

  with st.expander("Preview Entire Database Table", expanded=False):
    st.dataframe(history_df, use_container_width=True, hide_index=True)

st.divider()

# --- 2. Per-Player Change History ---
st.subheader("Player Update History & Diffs")

if "players_df" in st.session_state and not st.session_state.players_df.empty:
  roster_names = sorted(
      st.session_state.players_df["Player Name"].dropna().astype(str).unique().tolist(),
      key=str.lower,
  )
else:
  roster_names = sorted(
      history_df["player_name"].dropna().astype(str).unique().tolist()
      if not history_df.empty
      else [],
      key=str.lower,
  )

selected_player = st.selectbox(
    "Select Player from Roster",
    options=roster_names,
    index=None,
    placeholder="Choose a player to inspect changes...",
)

if selected_player:
  player_rows = (
      history_df[
          history_df["player_name"].astype(str).str.lower()
          == selected_player.strip().lower()
      ]
      .sort_values("id", ascending=True)
      .reset_index(drop=True)
  )

  if player_rows.empty:
    st.info(f"No resource entries recorded yet for **{selected_player}**.")
  else:
    compare_cols = [
        c for c in ALL_RESOURCE_COLUMNS if c not in ("id", "player_name", "updated_at")
    ]
    change_records = []

    for idx, row in player_rows.iterrows():
      if idx == 0:
        changes_text = "Initial submission"
      else:
        prev = player_rows.iloc[idx - 1]
        diffs = []
        for col in compare_cols:
          old_val = prev[col]
          new_val = row[col]
          if str(old_val) != str(new_val):
            diffs.append(f"{col}: {old_val} -> {new_val}")
        changes_text = " | ".join(diffs) if diffs else "No value changes"

      change_records.append({
          "id": int(row["id"]),
          "updated_at": row["updated_at"],
          "Changes vs Previous": changes_text,
          **{col: row[col] for col in compare_cols},
      })

    # Show newest first for easy review
    diffs_df = pd.DataFrame(change_records).sort_values("id", ascending=False).reset_index(drop=True)
    st.dataframe(diffs_df, use_container_width=True, hide_index=True)

st.divider()

# --- 3. Delete Entries (Troll / Bad Data Cleanup) ---
st.subheader("Delete Resource Entries")

if history_df.empty:
  st.info("No entries available to delete.")
else:
  filter_player = st.selectbox(
      "Filter Rows to Delete by Player (Optional)",
      options=["All Players"]
      + sorted(history_df["player_name"].dropna().astype(str).unique().tolist(), key=str.lower),
      index=0,
  )

  view_df = (
      history_df
      if filter_player == "All Players"
      else history_df[history_df["player_name"] == filter_player]
  ).copy()

  def _row_label(r) -> str:
    return (
        f"ID {int(r['id'])} | {r['player_name']} | {r['updated_at']} | "
        f"Power: {r['power_val']} | Tickets: {r['skill_tickets']} | "
        f"Shells: {r['Eggshells']} | Winders: {r['mount_clockwinders']}"
    )

  option_map = {_row_label(r): int(r["id"]) for _, r in view_df.iterrows()}
  selected_labels = st.multiselect(
      "Select Row(s) to Delete",
      options=list(option_map.keys()),
      placeholder="Pick one or more entries to remove...",
  )
  confirm_delete = st.checkbox("I confirm I want to permanently delete the selected row(s) from Turso.")

  if st.button("Delete Selected Entries", type="primary", disabled=not confirm_delete):
    ids_to_delete = [option_map[lbl] for lbl in selected_labels]
    ok, msg = delete_player_resource_rows(ids_to_delete)
    if ok:
      st.session_state.players_resources_df = None
      st.success(msg)
      st.rerun()
    else:
      st.error(msg)

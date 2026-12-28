import math
import streamlit as st
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager 
from pvp_utils import (
    ensure_player_resources_table,
    format_compact_input,
    load_player_resources,
    parse_stat_value,
    upsert_player_resources,
    skill_lvl_parse,
)

# catch bad arrivals
if not st.session_state.get("arrival"):
  st.switch_page("streamlit_app.py")
  st.stop()


st.title("Clan Resources & Combat Stats")

# First-run check: ensure the Turso table exists before querying
if "turso_resources_ready" not in st.session_state:
  ensure_player_resources_table()
  st.session_state.turso_resources_ready = True

# Pull player names from existing clan roster in session_state if available, else fallback
if "players_df" in st.session_state and not st.session_state.players_df.empty:
  roster_names = sorted(
      st.session_state.players_df["Player Name"].dropna().unique().tolist(),
      key=str.lower,
  )
else:
  roster_names = ["Mypleasure", "Kitty87", "BeardyMcBeard"]

saved_df = load_player_resources()
selected_player_box = st.selectbox(
    "Player Name (Clan Roster)",
    roster_names,
    index=None,
    placeholder="Select player to update...",
    label_visibility="collapsed",
)

selected_player = selected_player_box

existing = {}
if not saved_df.empty and selected_player in saved_df["player_name"].values:
  existing = (
      saved_df[saved_df["player_name"] == selected_player].iloc[0].to_dict()
  )


RARITY_COLS = [
    "Common",
    "Rare",
    "Epic",
    "Legendary",
    "Ultimate",
    "Mythic",
    "Heroic",
    "Infinite",
    "Eternal",
]

PET_EXAMPLES_BY_SKEW: dict[str, dict[str, str]] = {
    "Damage": {
        "Common": "Dog",
        "Rare": "Spider / Scorpion",
        "Epic": "Saber Tooth / Tiger",
        "Legendary": "Serpent / Kitsune",
        "Ultimate": "Electry",
        "Mythic": "Spectral Tiger",
        "Heroic": "White Lion Cub",
        "Infinite": "Ink Stag",
        "Eternal": "Cosmic Jellyfish",
    },
    "Balanced": {
        "Common": "Chicken / Cat / Mouse",
        "Rare": "Ostrich",
        "Epic": "Unicorn",
        "Legendary": "Cerberus",
        "Ultimate": "Enchanted Elk",
        "Mythic": "Baby Dragon",
        "Heroic": "Hover Bot",
        "Infinite": "Eclipse Mask",
        "Eternal": "Prism Crane",
    },
    "Health": {
        "Common": "Snail / Turtle",
        "Rare": "Hedgehog / Bear",
        "Epic": "Griffin / Panda",
        "Ultimate": "Treant",
        "Mythic": "Genie",
        "Heroic": "Crystal Golem",
        "Infinite": "Star Whale",
        "Eternal": "Golden Wisp",
    },
}

def _build_skew_help_text(selected_tier: str | None = None) -> str:
  lines = []
  for skew in ("Damage", "Balanced", "Health"):
    tier_map = PET_EXAMPLES_BY_SKEW[skew]
    parts = []
    for tier in RARITY_COLS:
      pet_name = tier_map.get(tier, None)
      if pet_name != None:
        parts.append(f"{tier}: {pet_name}")
    lines.append(f"**{skew}** pets: " + " | ".join(parts))
  return "\n\n".join(lines)


#CSS FOR 3 WIDE ROWS
st.markdown(
    """
    <style>
    [class*="st-key-hscroll_"] {
        position: relative;
        container-type: inline-size;
    }

    [class*="st-key-hscroll_"] [data-testid="stHorizontalBlock"] {
        overflow-x: auto;
        flex-wrap: nowrap !important;
        scrollbar-width: thin;
        scrollbar-color: rgba(245, 247, 250, 0.35) transparent;
        padding-right: 32px;
    }

    /* Keep columns from stretching or collapsing into narrow stacks */
    [class*="st-key-hscroll_"] [data-testid="stHorizontalBlock"] > div {
        flex: 0 0 auto !important;
        width: auto !important;
        min-width: 0 !important;
    }

    /* ~1/3 of the hscroll_ container width for number, text, and slider inputs */
    [class*="st-key-hscroll_"] [data-testid="stNumberInput"],
    [class*="st-key-hscroll_"] [data-testid="stTextInput"],
    [class*="st-key-hscroll_"] [data-testid="stSlider"] {
        width: clamp(104px, 31cqi, 180px) !important;
        min-width: 0 !important;
    }

    [class*="st-key-hscroll_"] [data-testid="stNumberInput"] > div,
    [class*="st-key-hscroll_"] [data-testid="stNumberInput"] > div > div,
    [class*="st-key-hscroll_"] [data-testid="stTextInput"] > div,
    [class*="st-key-hscroll_"] [data-testid="stTextInput"] > div > div,
    [class*="st-key-hscroll_"] [data-testid="stSlider"] > div {
        width: 100% !important;
        min-width: 0 !important;
    }

    [class*="st-key-hscroll_"] [data-testid="stNumberInput"] input,
    [class*="st-key-hscroll_"] [data-testid="stTextInput"] input {
        min-width: 0 !important;
        padding-left: 0.35rem !important;
        padding-right: 0.25rem !important;
        font-size: 0.85rem !important;
    }

    [class*="st-key-hscroll_"] [data-testid="stNumberInput"] button {
        width: 1.55rem !important;
        min-width: 1.55rem !important;
        padding: 0 !important;
    }

    /* Keep slider labels/values readable without pushing the row wider */
    [class*="st-key-hscroll_"] [data-testid="stSlider"] [data-testid="stTickBarMin"],
    [class*="st-key-hscroll_"] [data-testid="stSlider"] [data-testid="stTickBarMax"] {
        font-size: 0.72rem !important;
    }

    /* Non-scrolling right-edge fade overlay */
    [class*="st-key-hscroll_"]::after {
        content: "";
        position: absolute;
        top: 0;
        right: 0;
        bottom: 0;
        width: 44px;
        pointer-events: none;
        background: linear-gradient(
            to right,
            rgba(20, 24, 32, 0) 0%,
            rgba(20, 24, 32, 0.92) 100%
        );
        z-index: 2;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

@contextmanager
def hscroll_columns(name: str, spec, *, wrap: bool = False, **col_kwargs):
  with st.container(key=f"hscroll_{name}"):
    yield st.columns(spec, wrap=wrap, gap="xxsmall", vertical_alignment="bottom", **col_kwargs)


## form inputs ##
with st.form("clan_resources_form"):
  if selected_player == None:
    st.subheader("Choose player you wish to update")
  else:
    st.subheader(f"Stats & Resources — {selected_player}")

  d1, d2 = st.columns(2, vertical_alignment="top", wrap=False)
  with d1:
    st.write("Power is needed for day 6 modelling, please update large jumps in power before day 6.") 
  with d2:
    power_input = st.text_input(
        "Power (e.g. 25b)",
        value=format_compact_input(existing.get("power_val", 0.0)),
    )
    clan_tech_vials = st.number_input(
        "Clan Tech Vials",
        min_value=0,
        step=1,
        value=int(existing.get("clan_tech_vials", 0)),
    ) 

  f1, f2 = st.columns(2,wrap=False)
  with f1:
    hammers = st.number_input(
        "Hammers", min_value=0, step=1, value=int(existing.get("hammers", 0))
    )
  with f2:
    forge_lvl = st.number_input(
        "Forge level", min_value=1, step=1, max_value=50, value=int(existing.get("forge_lvl", 1)))

  st.divider()

  s1, s2 = st.columns(2,wrap=False)
  with s1:
    skill_tickets = st.number_input(
        "Skill Tickets",
        min_value=0,
        step=1,
        value=int(existing.get("skill_tickets", 0)),
    )
  with s2:
    cost_options = list(range(200, 138, -2))
    default_cost = int(existing.get("skill_summon_cost", 200))

    skill_summon_cost = st.select_slider(
        "Skill Summon Cost",
        options=cost_options,
        value=default_cost,
    )
    
  existing_skill_lvl = existing.get("skill_level", "1_0_0")
  ex_L, ex_sl, ex_A = skill_lvl_parse(existing_skill_lvl)
  with hscroll_columns("s3", 3) as (s3, s4, s5): 
    with s3:
      skill_level1 = st.number_input(
        "Skill Level",
        min_value=1,
        step=1,
        max_value=150,
        value=ex_L
      )
    with s4:
      skill_level2 = st.number_input(
        "Level Progression",
        min_value=0,
        step=1,
        max_value=1500,
        value=ex_sl
      )
    with s5:
      skill_level3 = st.number_input(
        "Skill Ascensions",
        min_value=0,
        step=1,
        max_value=3,
        value=ex_A
      )
  skill_level = f"{int(skill_level1)}_{int(skill_level2)}_{int(skill_level3)}"

  with st.expander("Where to find Summon Level, Level Progression & Ascensions", expanded=False):
    st.image(
        "assets/summon_progress_help.jpg",
        caption="Summon Level, Level Progression, and Ascensions.",
        width="stretch",
    )

  st.divider() 

  with hscroll_columns("e1", 3) as (e1, e2, e3):
    with e1:
      eggshells = st.number_input(
        "Eggshells",
        min_value=0, 
        step=1,
        value=int(existing.get("Eggshells", 0)),
      )
    with e2:
      pets_to_merge = st.number_input(
        "Mergers Available",
        min_value=0,
        step=1,
        value=int(existing.get("pets_to_merge", 0)),
      )
    with e3:
      egg_summon_chance = st.slider(
        "Egg Summon Chance",
        min_value=0,
        step=2,
        max_value=50,
        value=int(existing.get("egg_summon_chance", 0)),
      )
  
  ex_egg_summon_l = existing.get("egg_summon_lvl", "1_0_0")
  ex_e1, ex_e2, ex_e3 = skill_lvl_parse(ex_egg_summon_l)
  with hscroll_columns("e4", 3) as (e4, e5, e6):
    with e4:
      egg_summon_lvl1 = st.number_input(
        "Egg Summon Lvl",
        min_value=1,
        step=1,
        max_value=150, 
        value=ex_e1
      )
    with e5:
      egg_summon_lvl2 = st.number_input(
        "Level Progression",
        min_value=0,
        step=1,
        max_value=473, 
        value=ex_e2
      )
    with e6:
      egg_summon_lvl3 = st.number_input(
        "Pet Ascensions",
        min_value=0,
        step=1,
        max_value=3, 
        value=ex_e3
      )
  egg_summon_lvl=f"{egg_summon_lvl1}_{egg_summon_lvl2}_{egg_summon_lvl3}"

  # existing pet
  st.write("For accurate ascension data, please give values for your highest tier pet please:")
  pet_tier = st.segmented_control(
      "Pet rarity:", 
      RARITY_COLS,
      default=existing.get("pet_tier", "Legendary"), 
      selection_mode="single", 
      required=True,
      wrap=True,
  ) 
  st.write("What type of pet is it?") 
  pet_skew = st.segmented_control(
      "Pet type:", 
      ["Damage", "Balanced", "Health"],
      default=existing.get("pet_skew", "Balanced"), 
      selection_mode="single", 
      required=True,
      wrap=True,
      help=_build_skew_help_text(pet_tier),
     # label_visibility="collapsed",
  ) 
  with hscroll_columns("p1", 3) as (p1, p2, p3):
    with p1:
      pet_lvl = st.number_input("Pet level", min_value=1, step=1, max_value=100, value=existing.get("pet_lvl", 1))
    with p2:
      pet_dmg = st.text_input(
        "Damage (e.g. 69b)",
        value=format_compact_input(existing.get("pet_dmg", 0.0)),
        key=f"pet_dmg_{selected_player}",
      )
    with p3:
      pet_health = st.text_input(
        "Health (e.g. 552b)",
        value=format_compact_input(existing.get("pet_health", 0.0)),
        key=f"pet_health_{selected_player}",
      )

  st.divider()

  m1, m2 = st.columns(2, wrap=False)
  with m1:
    mount_clockwinders = st.number_input(
        "Mount Clockwinders",
        min_value=0,
        step=1,
        value=int(existing.get("mount_clockwinders", 0)),
    )
  with m2:
    mount_mergers = st.number_input(
        "Mount Mergers",
        min_value=0,
        step=1,
        value=int(existing.get("mount_mergers", 0)),
    )
  m3, m4 = st.columns(2, wrap=False)
  with m3:
    mount_cost_reduction = st.slider(
        "Mount Cost Reduction",
        min_value=0,
        step=1,
        max_value=30, 
        value=int(existing.get("mount_cost_reduction", 0)),
    )
  with m4:
    mount_extra_chance = st.slider(
        "Mount Summon Extra Chance",
        min_value=0,
        step=2, 
        max_value=50, 
        value=int(existing.get("mount_extra_chance", 0)),
    )

  with st.expander("Why cost reduction instead of cost?", expanded=False):
    st.caption(
        "The game rounds up cost for one mount, you can see this by looking at the cost of 15 mounts:"
    )
    rows = [
        {
            "Reduction": f"{r}%",
            "15 Mounts": math.ceil(50 * (1 - r / 100) * 15),
        }
        for r in range(0, 31)
    ]
    st.dataframe(
        rows,
        hide_index=True,
        width="stretch",
        column_config={
            "Reduction": st.column_config.TextColumn("Reduction", alignment="center"),
            "15 Mounts": st.column_config.NumberColumn(
                "15 Mounts",
                format="%,.0f",
                alignment="center",
            ),
        },
    )
 

  ex_mount_lvl = existing.get("mount_summon_lvl", "1_0_0") 
  ex_e1, ex_e2, ex_e3 = skill_lvl_parse(ex_mount_lvl)
  with hscroll_columns("m5", 3) as (m5, m6, m7):
    with m5:
      mount_summon_lvl1 = st.number_input(
        "Mount Summon Lvl",
        min_value=1,
        step=1,
        max_value=150, 
        value=ex_e1
      )
    with m6:
      mount_summon_lvl2 = st.number_input(
        "Level Progression",
        min_value=0,
        step=1,
        max_value=620,
        value=ex_e2
      )
    with m7:
      mount_summon_lvl3 = st.number_input(
        "Mount Ascensions",
        min_value=0,
        step=1,
        max_value=3,
        value=ex_e3
      )
  mount_summon_lvl = f"{mount_summon_lvl1}_{mount_summon_lvl2}_{mount_summon_lvl3}"


  # existing mount
  st.write("For accurate ascension data, please give values for your highest tier mount please:")
  mount_tier = st.segmented_control(
      "Mount rarity:", 
      RARITY_COLS,
      default=existing.get("mount_tier", "Legendary"), 
      selection_mode="single", 
      required=True,
      wrap=True,
  ) 

  with hscroll_columns("m8", 3) as (m8, m9, m10):
    with m8:
      mount_lvl = st.number_input("Mount level", min_value=1, step=1, max_value=100, value=existing.get("mount_lvl", 1))
    with m9:
      mount_dmg = st.text_input(
        "Damage (e.g. 69b)",
        value=format_compact_input(existing.get("mount_dmg", 0.0)),
        key=f"mount_damage_{selected_player}",
      )
    with m10:
      mount_health = st.text_input(
        "Health (e.g. 552b)",
        value=format_compact_input(existing.get("mount_health", 0.0)),
        key=f"mount_health_{selected_player}",
      )

  st.divider()

  if st.form_submit_button("Save to Database", use_container_width=True):
    try:
      parsed_power = parse_stat_value(power_input)
      parsed_pet_dmg = parse_stat_value(pet_dmg) 
      parsed_pet_health = parse_stat_value(pet_health)
      parsed_mount_dmg = parse_stat_value(mount_dmg) 
      parsed_mount_health = parse_stat_value(mount_health) 
    except ValueError as err:
      st.error(str(err))
    else:
      if upsert_player_resources({
          "player_name": selected_player,
          "power_val": parsed_power,
          "hammers": hammers,
          "forge_lvl": forge_lvl, 
          "skill_tickets": skill_tickets,
          "skill_summon_cost": skill_summon_cost,
          "skill_level": skill_level,
          "Eggshells": eggshells,
          "egg_summon_lvl": egg_summon_lvl,
          "egg_summon_chance": egg_summon_chance,
          "pets_to_merge": pets_to_merge,
          "pet_tier": pet_tier,
          "pet_skew": pet_skew, 
          "pet_lvl": pet_lvl,
          "pet_dmg": parsed_pet_dmg,
          "pet_health": parsed_pet_health,
          "mount_summon_lvl": mount_summon_lvl,
          "mount_clockwinders": mount_clockwinders,
          "mount_cost_reduction": mount_cost_reduction,
          "mount_extra_chance": mount_extra_chance,
          "mount_mergers": mount_mergers,
          "mount_tier": mount_tier, 
          "mount_lvl": mount_lvl,
          "mount_dmg": parsed_mount_dmg,
          "mount_health": parsed_mount_health, 
          "clan_tech_vials": clan_tech_vials,
      }):
        st.success(f"Saved {selected_player}'s stats and resources!")
      elif selected_player == None:
        st.error("Select player to update first troll!")
      else:
        st.error("Failed to update database. Please try again.") 



st.divider()

st.session_state.players_resources_df = load_player_resources()
saved_players_df = st.session_state.players_resources_df


def _current_war_week_start_utc(now_utc: datetime | None = None) -> datetime:
  """Returns Monday 00:00:00 UTC for the current weekly war cycle."""
  ref = now_utc or datetime.now(timezone.utc)
  monday_midnight = ref.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
      days=ref.weekday()
  )
  return monday_midnight


def _is_updated_this_week(updated_at_val, week_start_utc: datetime) -> bool:
  """Parses 'YYYY-MM-DD HH:MM UTC' (or ISO/timestamp strings) and checks if >= week_start_utc."""
  if not updated_at_val:
    return False
  raw = str(updated_at_val).strip()
  for fmt in ("%Y-%m-%d %H:%M UTC", "%Y-%m-%d %H:%M:%S UTC", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
    try:
      dt = datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc)
      return dt >= week_start_utc
    except ValueError:
      continue
  try:
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
      dt = dt.replace(tzinfo=timezone.utc)
    else:
      dt = dt.astimezone(timezone.utc)
    return dt >= week_start_utc
  except ValueError:
    return False


week_start_utc = _current_war_week_start_utc()

current_week_names_lower: set[str] = set()
if not saved_players_df.empty and "player_name" in saved_players_df.columns:
  for _, row in saved_players_df.iterrows():
    p_name = str(row.get("player_name") or "").strip()
    if not p_name:
      continue
    if _is_updated_this_week(row.get("updated_at"), week_start_utc):
      current_week_names_lower.add(p_name.lower())

saved_count = sum(
    1 for name in roster_names if name.strip().lower() in current_week_names_lower
)
outstanding_names = [
    name
    for name in roster_names
    if name.strip().lower() not in current_week_names_lower
]
outstanding_count = len(outstanding_names)

m1, m2 = st.columns(2, wrap=False)
m1.metric("Players Updated This Week", f"{saved_count} / {len(roster_names)}")
m2.metric("Players Outstanding This Week", outstanding_count)

updated_names = [
    name
    for name in roster_names
    if name.strip().lower() in current_week_names_lower
]

with st.expander(f"Players Outstanding ({outstanding_count})", expanded=False):
  col_out, col_upd = st.columns(2, wrap=False)

  with col_out:
    st.markdown(f"**Outstanding ({len(outstanding_names)})**")
    if outstanding_names:
      st.dataframe(
          {"Outstanding Players": outstanding_names},
          width="stretch",
          hide_index=True,
      )
    else:
      st.success("All roster players have updated their resources this week!")

  with col_upd:
    st.markdown(f"**Updated This Week ({len(updated_names)})**")
    if updated_names:
      st.dataframe(
          {"Updated Players": updated_names},
          width="stretch",
          hide_index=True,
      )
    else:
      st.info("No roster players have updated yet this week.") 

with st.expander("Saved Clan Resources", expanded=False):
  st.dataframe(saved_players_df, width="stretch", hide_index=True)

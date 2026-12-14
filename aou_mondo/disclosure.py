"""The All of Us disclosure floor: the one constant.

Any cell under 20 is not disclosable. The dashboard's cell publishing and tripwire
(`charmpheno:main:analysis/cloud/mondo_usage_cloud.py`: `usage_state`, `publish_cell`,
`assert_cells_safe`) are ported here with the dashboard driver (handoff step 3).
"""
EGRESS_FLOOR = 20

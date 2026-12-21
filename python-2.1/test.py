matches = [
    {"team": "Radnički", "goals": 2},
    {"team": "Partizan", "goals": 1},
    {"team": "Radnički", "goals": 1},
]

goals = {}
for m in matches:
    goals[m["team"]] = goals.get(m["team"],0) + m["goals"]

print(goals)   # {'Radnički': 3, 'Partizan': 1}
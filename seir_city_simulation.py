# -*- coding: utf-8 -*-
"""
SEIR City Simulation
====================

GitHub-ready version based on the original Colab SEIR city simulation.
- Removed direct Google Colab dependency.
- Reordered execution so simulation runs before final analysis/graphs.
- Saves outputs into the outputs/ folder.
- MP4 creation is attempted safely and skipped if ffmpeg is unavailable.
"""

import argparse
import math
import os
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.patches import Circle, Rectangle
import numpy as np

SIM_VERSION = "V2_GITHUB_READY"

# =====================================================
# 기본 설정
# =====================================================
CITY_SIZE = 100
POPULATION = 1000
CENTER_RADIUS = 20
MIDDLE_RADIUS = 40

BASE_INFECTION_PROB = 0.20
INFECTION_DISTANCE = 3
INITIAL_INFECTED = 5
RECOVERY_DAYS = 12
MIN_INCUBATION = 3
MAX_INCUBATION = 14

TEEN_RATIO = 0.17
EMPLOYED_RATIO = 0.63
UNEMPLOYED_RATIO = 1 - TEEN_RATIO - EMPLOYED_RATIO

NUM_SCHOOLS = 6
NUM_COMPANIES = 80
NUM_SHOPS = 120

DINNER_INTERVAL = 7
DINNER_INFECTION_MULTIPLIER = 3.0

STATE_COLORS = {
    "S": "blue",
    "E": "orange",
    "I": "red",
    "R": "green",
}


@dataclass(eq=False)
class Building:
    x: float
    y: float
    width: float
    height: float
    type: str


@dataclass
class Person:
    pid: int
    x: float
    y: float
    home_x: float = field(init=False)
    home_y: float = field(init=False)
    state: str = "S"
    infected_day: Optional[int] = None
    incubation_days: int = field(default_factory=lambda: random.randint(MIN_INCUBATION, MAX_INCUBATION))
    friends: List["Person"] = field(default_factory=list)
    company: Optional[Building] = None
    school: Optional[Building] = None
    role: str = "unemployed"

    def __post_init__(self):
        self.home_x = self.x
        self.home_y = self.y

    def move_random(self):
        self.x += random.uniform(-1, 1)
        self.y += random.uniform(-1, 1)
        self.x = max(0, min(CITY_SIZE, self.x))
        self.y = max(0, min(CITY_SIZE, self.y))


@dataclass
class City:
    people: List[Person] = field(default_factory=list)
    buildings: List[Building] = field(default_factory=list)
    schools: List[Building] = field(default_factory=list)
    companies: List[Building] = field(default_factory=list)
    shops: List[Building] = field(default_factory=list)
    day: int = 0
    snapshots: Dict[int, List[Dict[str, float]]] = field(default_factory=dict)
    stats: Dict[str, List[int]] = field(default_factory=lambda: {"S": [], "E": [], "I": [], "R": []})


def random_point_in_ring(r_min: float, r_max: float):
    cx = CITY_SIZE / 2
    cy = CITY_SIZE / 2
    angle = random.uniform(0, 2 * math.pi)
    r = random.uniform(r_min, r_max)
    x = max(0, min(CITY_SIZE, cx + r * math.cos(angle)))
    y = max(0, min(CITY_SIZE, cy + r * math.sin(angle)))
    return x, y


def generate_buildings(city: City):
    for _ in range(NUM_COMPANIES):
        rnd = random.random()
        if rnd < 0.60:
            x, y = random_point_in_ring(0, 15)
        elif rnd < 0.90:
            x, y = random_point_in_ring(15, 35)
        else:
            x, y = random_point_in_ring(35, 50)
        b = Building(x, y, 2, 2, "company")
        city.companies.append(b)
        city.buildings.append(b)

    for _ in range(NUM_SCHOOLS):
        x, y = random_point_in_ring(15, 40)
        b = Building(x, y, 4, 4, "school")
        city.schools.append(b)
        city.buildings.append(b)

    for _ in range(NUM_SHOPS):
        rnd = random.random()
        if rnd < 0.50:
            x, y = random_point_in_ring(0, 15)
        elif rnd < 0.85:
            x, y = random_point_in_ring(15, 35)
        else:
            x, y = random_point_in_ring(35, 50)
        b = Building(x, y, 2, 2, "shop")
        city.shops.append(b)
        city.buildings.append(b)


def create_population(city: City):
    num_teens = int(POPULATION * TEEN_RATIO)
    num_workers = int(POPULATION * EMPLOYED_RATIO)
    pid = 0

    def spawn_person():
        rnd = random.random()
        if rnd < 0.45:
            return random_point_in_ring(0, 15)
        if rnd < 0.85:
            return random_point_in_ring(15, 35)
        return random_point_in_ring(35, 50)

    for _ in range(num_teens):
        x, y = spawn_person()
        p = Person(pid, x, y)
        p.role = "student"
        p.school = random.choice(city.schools)
        city.people.append(p)
        pid += 1

    for _ in range(num_workers):
        x, y = spawn_person()
        p = Person(pid, x, y)
        p.role = "worker"
        p.company = random.choice(city.companies)
        city.people.append(p)
        pid += 1

    while len(city.people) < POPULATION:
        x, y = spawn_person()
        p = Person(pid, x, y)
        p.role = "unemployed"
        city.people.append(p)
        pid += 1


def initialize_infection(city: City):
    for person in random.sample(city.people, INITIAL_INFECTED):
        person.state = "I"
        person.infected_day = 0


def rebalance_companies(city: City):
    workers = [p for p in city.people if p.role == "worker"]
    companies = city.companies[:]
    company_members = {c: [] for c in companies}
    for p in workers:
        random.shuffle(companies)
        assigned = False
        for c in companies:
            if len(company_members[c]) < 5:
                company_members[c].append(p)
                p.company = c
                assigned = True
                break
        if not assigned:
            p.company = None
    return company_members


def create_friendships(city: City):
    people = city.people
    for person in people:
        target_num = random.randint(1, 10)
        candidates = [p for p in people if p.pid != person.pid]
        person.friends = random.sample(candidates, min(target_num, len(candidates)))


def distance(p1: Person, p2: Person):
    return math.sqrt((p1.x - p2.x) ** 2 + (p1.y - p2.y) ** 2)


def try_infect(source: Person, target: Person, city: City, multiplier: float = 1.0):
    if source.state != "I" or target.state != "S":
        return
    if distance(source, target) > INFECTION_DISTANCE:
        return
    if random.random() < min(1.0, BASE_INFECTION_PROB * multiplier):
        target.state = "E"
        target.infected_day = city.day


def update_incubation(city: City):
    for p in city.people:
        if p.state == "E" and p.infected_day is not None:
            if city.day - p.infected_day >= p.incubation_days:
                p.state = "I"


def update_recovery(city: City):
    for p in city.people:
        if p.state == "I" and p.infected_day is not None:
            if city.day - p.infected_day >= RECOVERY_DAYS:
                p.state = "R"


def friend_meetings(city: City):
    if city.day % 3 != 0:
        return
    for p in city.people:
        for friend in p.friends:
            meeting_x = random.uniform(0, CITY_SIZE)
            meeting_y = random.uniform(0, CITY_SIZE)
            old_px, old_py = p.x, p.y
            old_fx, old_fy = friend.x, friend.y
            p.x, p.y = meeting_x, meeting_y
            friend.x = meeting_x + random.uniform(-1, 1)
            friend.y = meeting_y + random.uniform(-1, 1)
            try_infect(p, friend, city)
            try_infect(friend, p, city)
            p.x, p.y = old_px, old_py
            friend.x, friend.y = old_fx, old_fy


def school_contacts(city: City):
    for school in city.schools:
        students = [p for p in city.people if p.role == "student" and p.school == school]
        if len(students) < 2:
            continue
        group = random.sample(students, min(20, len(students)))
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                try_infect(group[i], group[j], city)
                try_infect(group[j], group[i], city)


def company_contacts(city: City):
    for company in city.companies:
        workers = [p for p in city.people if p.company == company]
        if len(workers) < 2:
            continue
        for i in range(len(workers)):
            for j in range(i + 1, len(workers)):
                try_infect(workers[i], workers[j], city)
                try_infect(workers[j], workers[i], city)


def company_dinner(city: City):
    if city.day == 0 or city.day % DINNER_INTERVAL != 0:
        return
    shop_usage = {shop: 0 for shop in city.shops}
    for company in city.companies:
        workers = [p for p in city.people if p.company == company]
        if len(workers) < 2:
            continue
        available_shops = [s for s in city.shops if shop_usage[s] < 2]
        if not available_shops:
            continue
        shop = random.choice(available_shops)
        shop_usage[shop] += 1
        cx = shop.x + shop.width / 2
        cy = shop.y + shop.height / 2
        for p in workers:
            p.x = cx + random.uniform(-0.5, 0.5)
            p.y = cy + random.uniform(-0.5, 0.5)
        for i in range(len(workers)):
            for j in range(i + 1, len(workers)):
                try_infect(workers[i], workers[j], city, DINNER_INFECTION_MULTIPLIER)
                try_infect(workers[j], workers[i], city, DINNER_INFECTION_MULTIPLIER)


def record_statistics(city: City):
    for state in ["S", "E", "I", "R"]:
        city.stats[state].append(sum(p.state == state for p in city.people))


def save_snapshot(city: City):
    city.snapshots[city.day] = [{"x": p.x, "y": p.y, "state": p.state} for p in city.people]


def step(city: City):
    for p in city.people:
        p.move_random()
    friend_meetings(city)
    school_contacts(city)
    company_contacts(city)
    company_dinner(city)
    update_incubation(city)
    update_recovery(city)
    record_statistics(city)
    save_snapshot(city)
    city.day += 1


def create_city(seed: Optional[int] = None):
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    city = City()
    generate_buildings(city)
    create_population(city)
    initialize_infection(city)
    rebalance_companies(city)
    create_friendships(city)
    record_statistics(city)
    save_snapshot(city)
    return city


def draw_city(city: City, output_path: Optional[Path] = None, show: bool = False):
    fig, ax = plt.subplots(figsize=(10, 10))
    center_x = CITY_SIZE / 2
    center_y = CITY_SIZE / 2
    ax.add_patch(Circle((center_x, center_y), MIDDLE_RADIUS, alpha=0.08))
    ax.add_patch(Circle((center_x, center_y), CENTER_RADIUS, alpha=0.15))
    for b in city.companies:
        ax.add_patch(Rectangle((b.x, b.y), b.width, b.height, alpha=0.4))
    for b in city.schools:
        ax.add_patch(Rectangle((b.x, b.y), b.width, b.height, alpha=0.4))
    for b in city.shops:
        ax.add_patch(Rectangle((b.x, b.y), b.width, b.height, alpha=0.4))
    xs = [p.x for p in city.people]
    ys = [p.y for p in city.people]
    colors = [STATE_COLORS[p.state] for p in city.people]
    ax.scatter(xs, ys, c=colors, s=8)
    ax.set_xlim(0, CITY_SIZE)
    ax.set_ylim(0, CITY_SIZE)
    ax.set_title(f"Virus Simulation - Day {city.day}")
    if output_path:
        fig.savefig(output_path, dpi=300, bbox_inches="tight")
    if show:
        plt.show()
    plt.close(fig)


def plot_seir(city: City, output_path: Optional[Path] = None, show: bool = False):
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.plot(city.stats["S"], label="Susceptible")
    ax.plot(city.stats["E"], label="Exposed")
    ax.plot(city.stats["I"], label="Infected")
    ax.plot(city.stats["R"], label="Recovered")
    ax.set_xlabel("Day")
    ax.set_ylabel("People")
    ax.set_title("SEIR Epidemic Curve")
    ax.legend()
    ax.grid(True)
    if output_path:
        fig.savefig(output_path, dpi=300, bbox_inches="tight")
    if show:
        plt.show()
    plt.close(fig)


def analyze_simulation(city: City):
    infected = city.stats["I"]
    recovered = city.stats["R"]
    peak_day = int(np.argmax(infected))
    peak_infected = int(max(infected))
    final_recovered = int(recovered[-1])
    total_population = len(city.people)
    infection_rate = (final_recovered / total_population) * 100
    return {
        "total_population": total_population,
        "simulation_days": city.day,
        "peak_infected": peak_infected,
        "peak_day": peak_day,
        "final_recovered": final_recovered,
        "final_infection_rate_percent": infection_rate,
    }


def save_report(metrics: Dict[str, float], output_path: Path):
    lines = [
        "# SEIR Simulation Result", "",
        f"- Total population: {metrics['total_population']}",
        f"- Simulation days: {metrics['simulation_days']}",
        f"- Peak infected: {metrics['peak_infected']}",
        f"- Peak day: Day {metrics['peak_day']}",
        f"- Final recovered: {metrics['final_recovered']}",
        f"- Final infection rate: {metrics['final_infection_rate_percent']:.1f}%",
        "",
        "Generated by `seir_city_simulation.py`.",
    ]
    output_path.write_text("\n".join(lines), encoding="utf-8")


def create_mp4_simple(city: City, filename: Path, fps: int = 5):
    days = sorted(city.snapshots.keys())
    if not days:
        print("No snapshots available for animation.")
        return False
    fig, ax = plt.subplots(figsize=(8, 8))

    def update(day):
        ax.clear()
        snapshot = city.snapshots[day]
        grouped = {"S": ([], []), "E": ([], []), "I": ([], []), "R": ([], [])}
        for item in snapshot:
            xs, ys = grouped[item["state"]]
            xs.append(item["x"])
            ys.append(item["y"])
        for state, (xs, ys) in grouped.items():
            ax.scatter(xs, ys, s=5, label=state, c=STATE_COLORS[state])
        ax.set_xlim(0, CITY_SIZE)
        ax.set_ylim(0, CITY_SIZE)
        ax.set_title(f"Day {day}")
        ax.legend(loc="upper right")

    ani = animation.FuncAnimation(fig, update, frames=days, interval=1000 / fps)
    try:
        writer = animation.FFMpegWriter(fps=fps)
        ani.save(filename, writer=writer)
        print(f"Animation saved: {filename}")
        return True
    except Exception as e:
        print("MP4 creation skipped. Install ffmpeg to export mp4.")
        print("Reason:", e)
        return False
    finally:
        plt.close(fig)


def run_simulation(days: int, seed: Optional[int], make_animation: bool, show: bool):
    print("VERSION =", SIM_VERSION)
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)

    city = create_city(seed=seed)
    print("Population:", len(city.people))
    print("Companies:", len(city.companies))
    print("Schools:", len(city.schools))
    print("Shops:", len(city.shops))

    for _ in range(days):
        step(city)

    metrics = analyze_simulation(city)
    print("=" * 50)
    print("Simulation Result")
    print("=" * 50)
    for key, value in metrics.items():
        if isinstance(value, float):
            print(f"{key}: {value:.2f}")
        else:
            print(f"{key}: {value}")
    print("=" * 50)

    plot_seir(city, output_dir / "SEIR_Report_Graph.png", show=show)
    draw_city(city, output_dir / "City_Final_State.png", show=show)
    save_report(metrics, output_dir / "simulation_result.md")

    if make_animation:
        create_mp4_simple(city, output_dir / "virus_simulation.mp4", fps=5)

    print("Outputs saved in:", output_dir.resolve())
    return city, metrics


def parse_args():
    parser = argparse.ArgumentParser(description="SEIR city epidemic simulation")
    parser.add_argument("--days", type=int, default=100, help="simulation days")
    parser.add_argument("--seed", type=int, default=42, help="random seed for reproducibility")
    parser.add_argument("--animation", action="store_true", help="export mp4 animation if ffmpeg is available")
    parser.add_argument("--show", action="store_true", help="show plots interactively")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_simulation(days=args.days, seed=args.seed, make_animation=args.animation, show=args.show)

# SEIR City Simulation

A city-scale epidemic simulation based on the SEIR model.

This project models disease spread in a virtual city of 1,000 people. It includes population roles, city structure, school contact, workplace contact, friendship networks, and company dinner events.

## Features

- SEIR model: Susceptible, Exposed, Infected, Recovered
- 1,000-person virtual city
- Student, worker, and unemployed groups
- Centralized city structure
- School transmission
- Workplace transmission
- Friendship network meetings every 3 days
- Company dinner event every 7 days
- SEIR curve visualization
- Final city-state visualization
- Optional MP4 animation export

## Requirements

```bash
pip install -r requirements.txt
```

## Run

```bash
python seir_city_simulation.py
```

To create an MP4 animation, ffmpeg must be installed:

```bash
python seir_city_simulation.py --animation
```

You can also change the simulation duration:

```bash
python seir_city_simulation.py --days 150
```

## Output Files

The program saves result files in the `outputs/` folder.

- `SEIR_Report_Graph.png`
- `City_Final_State.png`
- `simulation_result.md`
- `virus_simulation.mp4` if animation export succeeds

## Research Context

This simulation was created to explore how social structures affect epidemic spread. Unlike a simple homogeneous SEIR model, this project includes schools, companies, shops, friendship networks, and company dinner gatherings to represent more realistic contact patterns.

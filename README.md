# Fasal Ki Raah — فصل کی راہ

![Python 3.12](https://img.shields.io/badge/Python-3.12-555b84) ![Backend](https://img.shields.io/badge/Backend-Django%205.2-36667c) ![Database](https://img.shields.io/badge/Database-PostgreSQL%20%7C%20SQLite-476a5b) ![Frontend](https://img.shields.io/badge/Frontend-HTML%20%C2%B7%20CSS%20%C2%B7%20JavaScript-765040)

Fasal Ki Raah is a student-built farm-to-market transport prototype for Sindh and Punjab, Pakistan. It explores a simple question: could a farmer with a small crop load use spare space on a vehicle already travelling toward the mandi instead of hiring the whole vehicle? Farmers can compare example transport costs and buyer offers, while drivers can list trips and respond to space requests. The figures in the public examples are illustrative, not live transport or crop quotes.

![Fasal Ki Raah homepage with the shipment planner and produce illustration](docs/homepage.jpg)

## Using the website

- **Plan a shipment.** Choose pickup and destination points, load weight and latest arrival time. Leave the date blank to explore fictional trips; enter a date to search posted driver listings.
- **Compare transport options.** See a farm-gate sale, a whole-vehicle hire and compatible shared trips side by side. The estimate deducts transport costs, fees and any expected unsold produce from the sale value.
- **Compare buyer offers.** Enter your own farm and mandi buyer quotes to see the amount you might keep after transport and market costs. The [price reference](data/README.md) provides historical context, not today's farm-gate quote.
- **Try the guided demo.** Walk through a 150 kg potato shipment from the farmer's and driver's perspectives without an account. The [narrated walkthrough](fasal/static/fasal/walkthrough.mp4) shows the current interface and offers [Urdu subtitles](fasal/static/fasal/walkthrough-ur.vtt).
- **Post and request space.** In the Django site, a driver can post a trip with a route, time, spare kilograms and rate. A signed-in farmer can request space. Driver acceptance reserves the requested weight; the booking records collection, delivery or cancellation.

Explore the [live Fasal Ki Raah website](https://fasal-ki-raah.vercel.app/) or go straight to the [practice demo](https://fasal-ki-raah.vercel.app/demo/). The hosted site is a prototype. Example routes and rates are fictional; no driver identity, buyer availability, payment or real-world delivery is verified by the demo.

## Run locally

Install Python 3.12 and Git. These PowerShell commands start the Django site with a local SQLite database:

```powershell
git clone https://github.com/MaahnoorRajan/fasal-ki-raah.git
cd fasal-ki-raah
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py import_market_prices
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8765
```

Open [the local website](http://127.0.0.1:8765/). The [run guide](docs/RUN-DEMO.md) explains the sample routes, two-account request flow and checks. To explore the fictional price comparison without installing Python, download and open [the standalone HTML demo](Open%20Fasal%20Ki%20Raah.html).

## Project guide

| Path | Contents |
| --- | --- |
| `fasal/` | Django views, forms, models, route matching, templates and frontend assets |
| `fasal/static/fasal/` | Styles, images, demo script, video and subtitles |
| `matching_lab/` | Small Python matching exercise and tests |
| `data/` | Versioned public price observations and provenance notes |
| `docs/` | Setup, deployment, research notes and the [project plan](docs/PROJECT-PLAN.md) |
| `tools/` | Offline preview export and checks |

The [deployment guide](docs/DEPLOYMENT.md) covers environment settings and database storage. The [discovery kit](docs/DISCOVERY.md), [potato case study](docs/POTATO-CASE.md) and [transport cost examples](docs/FREIGHT-BENCHMARKS.md) separate research from assumptions in the interface.

## Status and credits

The working prototype supports trip search, driver listings, space requests and booking status changes. It still needs field research, verified participants, operational support and real shipment trials before it could be used as a transport service. The current delivery confirmation depends on the farmer checking with the recipient. The calculator shows estimated sale proceeds before crop production costs, not farm profit or proven savings.

Maahnoor Rajan develops this learning project with AI assistance. The homepage produce crate is an AI-generated illustration. The owner supplied the harvest photograph; its photographer and location are unverified. The regional photographs use [Punjab wheat fields under CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:View_of_wheat_fields_and_mountains_in_Punjab,_Pakistan.jpg) and [farmland near Hyderabad, Sindh under CC BY 2.0](https://commons.wikimedia.org/wiki/File:Hyderabad_(Wheat_Farms).jpg). The [data notes](data/README.md) credit the public price sources and explain their limits.

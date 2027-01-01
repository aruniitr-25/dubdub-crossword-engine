"""Made-up news for tests and offline demos. Every story is fictional and titled as a fixture URL."""
from __future__ import annotations

import random
from datetime import date

from ..schemas import Article
from .providers import NewsProvider, article_id

NAMES = ("Arden Bellow Castor Dorner Ember Fenton Garland Harlow Ingram Jasper Keller Lennox Merton Norris "
         "Orton Parsons Quill Renner Selby Tanner Umber Vester Walton Yardley Alden Benton Carter Denton "
         "Easton Foster Gilmore Hester Irving Jensen Lester Morton Nelson Osten Porter Ronan Stanton Trent").split()
PLACES = ("Almere Brenton Corsley Delmont Estoria Farley Glendale Harwich Inverton Kelso Lorne Marston Norden "
          "Oakham Penrose Redcar Salterne Tarrant Verona Weston").split()
STORIES = {
    "sports": [
        ("{n} {thing} earns {p} late win", "goal header penalty tackle sprint volley save".split()),
        ("{p} celebrate as {n} claims {thing}", "medal title trophy wicket century record".split())],
    "entertainment": [
        ("{n} {thing} opens to long queues in {p}", "musical sequel comedy thriller concert opera drama".split()),
        ("{n} announces {thing} recorded in {p}", "album single ballad duet anthem".split())],
    "current_affairs": [
        ("{n} defends {thing} before {p} vote", "budget treaty reform tariff pension subsidy".split()),
        ("{p} firm names {n} to lead {thing}", "merger takeover startup audit network".split())],
    "other": [
        ("{p} residents welcome {n} after {thing}", "storm eclipse blizzard flood heatwave".split())],
}
DETAILS = ("orchard lantern harbour stadium committee captain engineer violin teacher railway telescope garden "
           "minister referee orchestra satellite notebook bridge bakery carpenter compass dentist elevator "
           "fountain gardener hospital island journal kettle library magnet needle ocean painter quarry rocket "
           "sculptor tailor umbrella village whistle archer blanket candle diamond engine feather guitar helmet "
           "insect jacket kitchen ladder mirror nurse oven piano rabbit saddle tunnel valley window "
           "anchor beacon chimney dagger easel falcon gallery hammer iceberg jungle kayak lagoon meadow nectar").split()


class FixtureProvider(NewsProvider):
    name = "fixture"

    def fetch(self, day: date) -> list[Article]:
        rng = random.Random(f"fixture-{day}")
        names, places = rng.sample(NAMES, len(NAMES)), PLACES[:]
        details = rng.sample(DETAILS, len(DETAILS))
        out = []
        for category, stories in STORIES.items():
            for i in range(9 if category != "other" else 6):
                template, things = stories[i % len(stories)]
                n, p, thing = names.pop(), rng.choice(places), rng.choice(things)
                a, b = details.pop(), details.pop()
                coach = rng.choice(NAMES)
                title = template.format(n=n, p=p, thing=thing).capitalize()
                title = title.replace(n.lower(), n).replace(p.lower(), p)
                text = (f"{title}. The {thing} drew {rng.randint(200, 9000)} people to {p} on the day. "
                        f"Organisers credited the {a} near the old mill for making the event possible. "
                        f"{coach} told reporters that {n} had prepared for {rng.randint(3, 40)} weeks. "
                        f"A local {b} was later named as the surprise guest of the evening. "
                        f"Officials in {p} said that a full review of the day would follow within a month, "
                        f"and that similar plans were being considered by neighbouring districts next spring. "
                        f"Nobody expected the turnout, and several shops stayed open until midnight to serve the visitors.")
                url = f"https://example.com/fixture/{day}/{category}-{i}"
                out.append(Article(id=article_id(url), title=title, url=url, published_date=day,
                                   category=category, section=f"{category}-{i % 2}", text=text))
        return out

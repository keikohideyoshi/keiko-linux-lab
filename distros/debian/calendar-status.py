#!/usr/bin/env python3
"""Optional local calendar widgets. Uses dates, not seconds across DST changes."""
import argparse
from datetime import date, timedelta
import json
import os
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")/"keiko-lab/schedule.json"
DAYS = ("hétfő", "kedd", "szerda", "csütörtök", "péntek", "szombat", "vasárnap")

def week_type(target, anchor):
    return "A" if ((target-anchor).days//7)%2==0 else "B"

def countdown(today):
    target = date(today.year, 12, 24)
    if today > target:
        target = date(today.year+1, 12, 24)
    return (target-today).days

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["week","schedule","christmas"])
    parser.add_argument("--date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--today", action="store_true", help="Show today's schedule instead of next weekday")
    args=parser.parse_args()
    today=args.date
    if args.mode=="christmas":
        days=countdown(today)
        print("Ma van szenteste!" if days==0 else f"Szentestéig {days} nap van hátra.")
        return
    try:
        config=json.loads(CONFIG.read_text(encoding="utf-8"))
        anchor=date.fromisoformat(config["a_week_monday"])
        if anchor.weekday()!=0:
            raise ValueError("Anchor is not Monday")
        if args.mode=="week":
            print(week_type(today,anchor)+" hét")
            return
        target=today if args.today else today+timedelta(days=1)
        if not args.today:
            while target.weekday()>=5:
                target+=timedelta(days=1)
        week=week_type(target,anchor)
        entries=config.get("weeks",{}).get(week,{}).get(str(target.weekday()+1),[])
        if not isinstance(entries,list) or not all(isinstance(item,str) for item in entries):
            raise ValueError("Invalid schedule entries")
        print(f"{target.isoformat()} ({DAYS[target.weekday()]}, {week} hét):")
        print("\n".join(entries) if entries else "Nincs beállított program.")
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        print("Nincs érvényes helyi naptárbeállítás.")

if __name__=="__main__":
    main()

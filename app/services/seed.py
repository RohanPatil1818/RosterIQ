from datetime import date
from sqlalchemy import select
from app import models as m

NAMES = ['Amit Rao', 'Nisha Shah', 'Vikram Sen', 'Maya Das', 'Arjun Mehta', 'Isha Nair', 'Kabir Jain', 'Tara Singh', 'Dev Malhotra', 'Riya Kapoor', 'Neel Bose', 'Anaya Roy', 'Kiran Iyer', 'Sana Khan', 'Rohan Patel', 'Meera Joshi', 'Aditya Bhat', 'Zoya Ali', 'Sahil Verma', 'Diya Menon', 'Aarav Sethi', 'Pooja Rao', 'Varun Paul', 'Sneha Gupta', 'Yash Arora', 'Leena Dutt', 'Rahul Soni', 'Priya Gill', 'Ishaan Shah', 'Asha Thomas', 'Nitin Desai', 'Avni Saha', 'Farah Mir']
BRANDS = ['GlowCare', 'UrbanNest', 'PureLeaf', 'StrideLab', 'PetalBox', 'TerraHome', 'CloudWear', 'FreshRoot', 'BloomWell', 'NovaGear', 'KindKitchen', 'DailyDew', 'PeakFuel', 'MoonCraft', 'TrueThread', 'OliveLane', 'BrightBowl', 'CoastLiving', 'WildGrain', 'SoftStep', 'LumaBeauty', 'FitOrbit', 'BrewHouse', 'GreenBasket', 'AuraLiving']


def seed(db):
    state = db.get(m.SystemState, 1)
    if not state:
        state = m.SystemState(id=1, seeded=False)
        db.add(state)
        db.flush()
    if state.seeded:
        return False
    # Atomic seed; never overwrite manager edits on subsequent startups.
    if db.scalar(select(m.Employee.id).limit(1)):
        raise ValueError('Unmarked existing dataset: refusing to mix demonstration data with user data')
    pods = [m.Pod(name=name) for name in ('Atlas', 'Beacon', 'Cedar')]
    calendars = [m.OperatingCalendar(name='A · Always open', weekdays=list(range(7)), holiday_closed=False),
        m.OperatingCalendar(name='B · Daily, public holidays off', weekdays=list(range(7)), holiday_closed=True),
        m.OperatingCalendar(name='C · Monday–Saturday', weekdays=list(range(6)), holiday_closed=True)]
    processes = [m.Process(name=name) for name in ('Customer Support', 'Abandoned Cart', 'NDR', 'Retention')]
    db.add_all(pods + calendars + processes)
    db.flush()
    employees = []
    for index, name in enumerate(NAMES):
        employee = m.Employee(name=name, code=f'RIQ-{index+1:03}', pod_id=pods[index // 11].id, is_lead=index % 11 == 0)
        employees.append(employee)
        db.add(employee)
    db.flush()
    for index, employee in enumerate(employees):
        db.add(m.Preference(employee_id=employee.id, weekday=(6 if index % 3 == 0 else index % 6), weight=2))
    cursor = 20
    brand_bps = []
    for index, name in enumerate(BRANDS):
        if index < 20:
            primary = [index]
        else:
            size = 2 if index < 22 else 3
            primary = list(range(cursor, cursor + size))
            cursor += size
        brand = m.Brand(name=name, pod_id=employees[primary[0]].pod_id, calendar_id=calendars[index % 3].id)
        db.add(brand)
        db.flush()
        bps = []
        for pidx in range(3 if index < 20 else 4):
            # GlowCare demonstrates a single employee with three distinct process calendars.
            cal = calendars[pidx].id if index == 0 else None
            bp = m.BrandProcess(brand_id=brand.id, process_id=processes[pidx].id, calendar_id=cal,
                workload_minutes=60, minimum_staff=2 if index == 22 and pidx == 0 else 1)
            db.add(bp)
            db.flush()
            bps.append(bp)
            if index < 20:
                assigned = primary
            elif index == 22 and pidx == 0:
                assigned = primary  # three eligible primaries, two required
            else:
                assigned = [primary[pidx % len(primary)]]
                if pidx == 3:
                    assigned = primary  # shared process
            for i in assigned:
                db.add(m.Allocation(employee_id=employees[i].id, brand_process_id=bp.id, role='primary'))
            # Two real operational employees, with ordinary capacity and rest limits.
            backup_indexes = [(primary[0] + 1) % 33, (primary[-1] + 4) % 33]
            for i in sorted(set(backup_indexes) - set(assigned)):
                db.add(m.Allocation(employee_id=employees[i].id, brand_process_id=bp.id, role='backup'))
        brand_bps.append(bps)
    # Cross-brand eligibility is explicit. This employee is primary for one brand, backup for another.
    db.add(m.CoverageRule(brand_process_id=brand_bps[22][0].id, weekday=5, minimum_staff=1))
    db.add_all([m.Holiday(name='Fictional winter holiday', on_date=date(2026, 12, 25)),
        m.Holiday(name='Fictional new year holiday', on_date=date(2027, 1, 1)),
        m.Leave(employee_id=employees[5].id, start_date=date(2026, 12, 8), end_date=date(2026, 12, 9), note='Planned personal leave'),
        m.Leave(employee_id=employees[14].id, start_date=date(2026, 12, 17), end_date=date(2026, 12, 17), kind='CO', note='Approved earned comp-off'),
        m.Availability(employee_id=employees[9].id, on_date=date(2026, 12, 15), capacity_minutes=240)])
    state.seeded = True
    db.flush()
    return True

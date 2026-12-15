"""
Government holidays for 2027, transcribed from the official notifications and checked line by line
against them (dates and weekdays). Entries we could only find in secondary reports are stored as
"unverified": they stay hidden from customers until an admin confirms them against the original.

Sources
- DoPT O.M. No. 12/2/2023-JCA dated 16.07.2026 ("Holidays to be observed in Central Government Offices
  during the year 2027"), Annexure-I (holidays) and Annexure-II (restricted holidays), as circulated by
  Department of Posts letter No. Y-21/2/2026-PE-II-DOP dated 08.09.2026.
- Kerala Gazette Extraordinary Vol. XV No. 2801 dated 18.10.2026: G.O.(P) No. 20/2026/GAD dated
  18.09.2026 (public holidays under the Negotiable Instruments Act, 1881, for 2027).
"""
from __future__ import annotations

DOPT = "DoPT O.M. No. 12/2/2023-JCA dated 16.07.2026"
DOPT_I = f"{DOPT}, Annexure-I"
DOPT_II = f"{DOPT}, Annexure-II (restricted holidays)"
KL = "Kerala Gazette Extraordinary No. 2801 (18.10.2026), G.O.(P) No. 20/2026/GAD"
KL_WEEKEND = f"{KL}, para 2 (falls on a Sunday / second Saturday)"
KL_NEWS = "Reported from the Kerala Gazette of 18.10.2026 (general holidays list): not yet checked against the gazette text"
MOON = "Date may change depending on the sighting of the Moon"

INDIA_SET = {
    "code": "in-national-fixed",
    "name": "India: Government of India holidays",
    "region": "IN",
    "default_enabled": True,
    "description": "National holidays, Central Government holidays (Annexure-I) and restricted holidays (Annexure-II) for 2027.",
    "source_note": f"{DOPT}; Annexures I and II checked against the signed copy circulated by Department of Posts (08.09.2026).",
    "fill_color": "#FCE9E8", "border_color": "#E7B7B4", "text_color": "#A83232", "label_color": "#9E3434",
}

KERALA_SET = {
    "code": "in-kl",
    "name": "Kerala: Government of Kerala public holidays",
    "region": "IN-KL",
    "default_enabled": False,
    "description": "Public holidays declared by the Government of Kerala for 2027.",
    "source_note": f"{KL}. Second Saturdays and Sundays are also public holidays.",
    "fill_color": "#F0EDE4", "border_color": "#DDD3BD", "text_color": "#78633D", "label_color": "#78633D",
}

# (date, name, display_name, category, occasion, source, verified, notes, is_public, is_active)
INDIA_2027 = [
    ("2027-01-26", "Republic Day", "", "national", "republic-day", DOPT_I, True, "", True, True),
    ("2027-08-15", "Independence Day", "", "national", "independence-day", DOPT_I, True, "", True, True),
    ("2027-10-02", "Gandhi Jayanti", "", "national", "gandhi-jayanti", f"{DOPT_I} (Mahatma Gandhi's Birthday)", True, "", True, True),
    ("2027-03-10", "Id-ul-Fitr", "", "central", "id-ul-fitr", DOPT_I, True, MOON, True, True),
    ("2027-03-23", "Holi", "", "central", "holi", DOPT_I, True, "", True, True),
    ("2027-03-26", "Good Friday", "", "central", "good-friday", DOPT_I, True, "", True, True),
    ("2027-04-15", "Ram Navami", "", "central", "ram-navami", DOPT_I, True, "", True, True),
    ("2027-04-19", "Mahavir Jayanti", "", "central", "mahavir-jayanti", DOPT_I, True, "", True, True),
    ("2027-05-17", "Id-ul-Zuha (Bakrid)", "Bakrid", "central", "bakrid", DOPT_I, True, MOON, True, True),
    ("2027-05-20", "Budha Purnima", "", "central", "budha-purnima", DOPT_I, True, "", True, True),
    ("2027-06-16", "Muharram", "", "central", "muharram", DOPT_I, True, MOON, True, True),
    ("2027-08-15", "Milad-un-Nabi or Id-e-Milad (Prophet Mohammad's Birthday)", "Milad-un-Nabi", "central", "milad-un-nabi", DOPT_I, True, MOON, True, True),
    ("2027-08-25", "Janmashtami (Vaishnav)", "Janmashtami", "central", "janmashtami", DOPT_I, True, "", True, True),
    ("2027-10-09", "Dussehra (Vijaya Dashmi)", "Dussehra", "central", "dussehra", DOPT_I, True, "", True, True),
    ("2027-10-29", "Diwali (Deepavali)", "Diwali", "central", "deepavali", DOPT_I, True, "", True, True),
    ("2027-11-14", "Guru Nanak's Birthday", "Guru Nanak Jayanti", "central", "guru-nanak-jayanti", DOPT_I, True, "", True, True),
    ("2027-12-25", "Christmas Day", "Christmas", "central", "christmas", DOPT_I, True, "", True, True),
    # Annexure-II: restricted holidays (an employee may take any two)
    ("2027-01-01", "New Year's Day", "", "restricted", "new-year", DOPT_II, True, "", False, True),
    ("2027-01-14", "Makar Sankranti / Magha Bihu", "Makar Sankranti", "restricted", "makar-sankranti", DOPT_II, True, "", False, True),
    ("2027-01-15", "Pongal, Guru Gobind Singh's Birthday", "Pongal", "restricted", "pongal", DOPT_II, True, "", False, True),
    ("2027-02-11", "Sri Panchami, Basant Panchami", "Basant Panchami", "restricted", "basant-panchami", DOPT_II, True, "", False, True),
    ("2027-02-19", "Shiva Ji Jayanti", "", "restricted", "shivaji-jayanti", DOPT_II, True, "", False, True),
    ("2027-02-20", "Guru Ravi Das's Birthday", "Guru Ravidas Jayanti", "restricted", "ravidas-jayanti", DOPT_II, True, "", False, True),
    ("2027-03-02", "Swami Dayananda Saraswati's Birthday", "Dayananda Jayanti", "restricted", "dayananda-jayanti", DOPT_II, True, "", False, True),
    ("2027-03-05", "Jamat-Ul-Vida", "", "restricted", "jamat-ul-vida", DOPT_II, True, "", False, True),
    ("2027-03-06", "Maha Shivratri", "", "restricted", "maha-shivratri", DOPT_II, True, "", False, True),
    ("2027-03-22", "Holika Dahan, Dolyatra", "Holika Dahan", "restricted", "holika-dahan", DOPT_II, True, "", False, True),
    ("2027-03-28", "Easter Sunday", "Easter", "restricted", "easter", DOPT_II, True, "", False, True),
    ("2027-04-07", "Chaitra Sukladi / Gudi Padava / Ugadi / Cheti Chand / 1st Navratra", "Ugadi", "restricted", "ugadi", DOPT_II, True, "", False, True),
    ("2027-04-14", "Vaisakhi / Vishu / Meshadi (Tamil New Year's Day)", "Vaisakhi", "restricted", "vaisakhi", DOPT_II, True, "", False, True),
    ("2027-04-15", "Vaisakhadi (Bengal) / Bahag Bihu (Assam)", "Bahag Bihu", "restricted", "bahag-bihu", DOPT_II, True, "", False, True),
    ("2027-05-09", "Guru Rabindranath Tagore's Birthday", "Tagore Jayanti", "restricted", "tagore-jayanti", DOPT_II, True, "", False, True),
    ("2027-07-05", "Rath Yatra", "", "restricted", "rath-yatra", DOPT_II, True, "", False, True),
    ("2027-08-15", "Parsi New Year's Day / Navroz", "Navroz", "restricted", "navroz", DOPT_II, True, "", False, True),
    ("2027-08-17", "Raksha Bandhan", "", "restricted", "raksha-bandhan", DOPT_II, True, "", False, True),
    ("2027-09-04", "Ganesh Chaturthi / Vinayak Chaturthi", "Ganesh Chaturthi", "restricted", "ganesh-chaturthi", DOPT_II, True, "", False, True),
    ("2027-09-12", "Onam or Thiru Onam Day", "Thiruvonam", "restricted", "thiruvonam", DOPT_II, True, "", False, True),
    ("2027-10-06", "Dussehra (Saptami)", "Durga Saptami", "restricted", "durga-saptami", DOPT_II, True, "", False, True),
    ("2027-10-07", "Dussehra (Mahashtami)", "Mahashtami", "restricted", "mahashtami", DOPT_II, True, "", False, True),
    ("2027-10-08", "Dussehra (Mahanavmi)", "Mahanavami", "restricted", "mahanavami", DOPT_II, True, "", False, True),
    ("2027-10-15", "Maharishi Valmiki's Birthday", "Valmiki Jayanti", "restricted", "valmiki-jayanti", DOPT_II, True, "", False, True),
    ("2027-10-18", "Karaka Chaturthi (Karwa Chouth)", "Karwa Chauth", "restricted", "karwa-chauth", DOPT_II, True, "", False, True),
    ("2027-10-28", "Naraka Chaturdasi", "", "restricted", "naraka-chaturdasi", DOPT_II, True, "", False, True),
    ("2027-10-30", "Govardhan Puja", "", "restricted", "govardhan-puja", DOPT_II, True, "", False, True),
    ("2027-10-31", "Bhai Duj", "", "restricted", "bhai-duj", DOPT_II, True, "", False, True),
    ("2027-11-04", "Pratihar Shashthi or Surya Shashthi (Chhath Puja)", "Chhath Puja", "restricted", "chhath-puja", DOPT_II, True, "", False, True),
    ("2027-11-24", "Guru Teg Bahadur's Martyrdom Day", "Guru Teg Bahadur Martyrdom", "restricted", "guru-teg-bahadur", DOPT_II, True, "", False, True),
    ("2027-12-12", "Hazarat Ali's Birthday", "Hazarat Ali Jayanti", "restricted", "hazarat-ali", DOPT_II, True, "", False, True),
    ("2027-12-24", "Christmas Eve", "", "restricted", "christmas-eve", DOPT_II, True, "", False, True),
]

KERALA_2027 = [
    ("2027-01-02", "Mannam Jayanthi", "", "kerala_public", "mannam-jayanthi", KL, True, "", True, True),
    ("2027-01-26", "Republic Day", "", "kerala_public", "republic-day", KL, True, "", True, True),
    ("2027-03-06", "Maha Sivarathri", "", "kerala_public", "maha-shivratri", KL, True, "", True, True),
    ("2027-03-10", "Id-ul-Fitr (Ramzan)", "Ramzan", "kerala_public", "id-ul-fitr", KL, True, MOON, True, True),
    ("2027-03-25", "Maundy Thursday", "", "kerala_public", "maundy-thursday", KL, True, "", True, True),
    ("2027-03-26", "Good Friday", "", "kerala_public", "good-friday", KL, True, "", True, True),
    ("2027-04-01", "Annual closing of accounts of Commercial and Co-operative banks", "Bank closing", "observance", "bank-closing", KL, True,
     "Bank holiday only; off by default", False, False),
    ("2027-04-14", "Dr. B. R. Ambedkar Jayanthi", "Ambedkar Jayanthi", "kerala_public", "ambedkar-jayanti", KL, True, "", True, True),
    ("2027-04-15", "Vishu", "", "kerala_public", "vishu", KL, True, "", True, True),
    ("2027-05-01", "May Day", "", "kerala_public", "may-day", KL, True, "", True, True),
    ("2027-05-17", "Id-ul-Ad'ha (Bakrid)", "Bakrid", "kerala_public", "bakrid", KL, True, MOON, True, True),
    ("2027-08-24", "Sreekrishna Jayanthi", "", "kerala_public", "janmashtami", KL, True, "", True, True),
    ("2027-08-28", "Ayyan Kali Jayanthi", "", "kerala_public", "ayyankali-jayanthi", KL, True, "", True, True),
    ("2027-09-15", "Sree Narayana Guru Jayanthi", "", "kerala_public", "sree-narayana-guru-jayanthi", KL, True, "", True, True),
    ("2027-09-22", "Sree Narayana Guru Samadhi", "", "kerala_public", "sree-narayana-guru-samadhi", KL, True, "", True, True),
    ("2027-10-02", "Gandhi Jayanthi", "", "kerala_public", "gandhi-jayanti", KL, True, "", True, True),
    ("2027-10-28", "Deepavali", "", "kerala_public", "deepavali", KL, True, "", True, True),
    ("2027-12-25", "Christmas", "", "kerala_public", "christmas", KL, True, "", True, True),
    # para 2: occasions on second Saturdays / Sundays
    ("2027-03-28", "Easter", "", "kerala_public", "easter", KL_WEEKEND, True, "Sunday", True, True),
    ("2027-08-14", "Milad-i-Sherif (Birthday of Prophet Muhammed)", "Milad-i-Sherif", "kerala_public", "milad-un-nabi", KL_WEEKEND, True, "Second Saturday", True, True),
    ("2027-08-15", "Independence Day", "", "kerala_public", "independence-day", KL_WEEKEND, True, "Sunday", True, True),
    ("2027-09-11", "First Onam", "", "kerala_public", "first-onam", KL_WEEKEND, True, "Second Saturday", True, True),
    ("2027-09-12", "Thiruvonam", "", "kerala_public", "thiruvonam", KL_WEEKEND, True, "Sunday", True, True),
    ("2027-10-09", "Mahanavami", "", "kerala_public", "mahanavami", KL_WEEKEND, True, "Second Saturday", True, True),
    ("2027-10-10", "Vijayadasami", "", "kerala_public", "vijayadasami", KL_WEEKEND, True, "Sunday", True, True),
    # general-holidays list: reported, not yet checked against the gazette text → hidden until verified
    ("2027-06-15", "Muharram", "", "kerala_public", "muharram", KL_NEWS, False, MOON, True, True),
    ("2027-08-02", "Karkidaka Vavu", "", "kerala_public", "karkidaka-vavu", KL_NEWS, False, "", True, True),
    ("2027-09-13", "Third Onam", "", "kerala_public", "third-onam", KL_NEWS, False, "", True, True),
    ("2027-09-14", "Fourth Onam", "", "kerala_public", "fourth-onam", KL_NEWS, False, "", True, True),
]


def load(HolidaySet, Holiday, year: int = 2027) -> None:
    """Create or update the 2027 sets. Safe to re-run; admin edits to other rows are kept."""
    for spec, rows in ((INDIA_SET, INDIA_2027), (KERALA_SET, KERALA_2027)):
        fields = {k: v for k, v in spec.items() if k != "code"}
        hs = HolidaySet.objects.filter(code=spec["code"], year=year).order_by("-version").first()
        if hs is None:
            hs = HolidaySet.objects.create(code=spec["code"], year=year, version=1, **fields)
        else:
            for k, v in fields.items():
                setattr(hs, k, v)
        hs.is_published = True
        hs.is_active = True
        hs.save()
        for date, name, display, category, occasion, source, verified, notes, is_public, is_active in rows:
            row = Holiday.objects.filter(holiday_set=hs, date=date, occasion=occasion).first() or \
                Holiday.objects.filter(holiday_set=hs, date=date, name=name).first() or Holiday(holiday_set=hs, date=date)
            row.name = name
            row.display_name = display
            row.category = category
            row.occasion = occasion
            row.source = source[:255]
            row.verification_status = "verified" if verified else "unverified"
            row.notes = notes
            row.is_public = is_public
            row.is_active = is_active
            row.save()

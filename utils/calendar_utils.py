import calendar
from datetime import datetime, date
from typing import List, Optional
import matplotlib
matplotlib.use('Agg') # Set non-interactive backend
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import io

class CalendarUtils:
    def __init__(self):
        self.cal = calendar.Calendar(firstweekday=6)  # Sunday start

    def fetch_image(self, url: str) -> Optional[object]:
        import requests
        from PIL import Image
        try:
            # Add User-Agent to avoid being blocked by CDN
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) width/1.0'}
            resp = requests.get(url, timeout=5, headers=headers)
            if resp.status_code == 200:
                img = Image.open(io.BytesIO(resp.content))
                return img
            else:
                print(f"Failed to fetch image: {url} [{resp.status_code}]")
        except Exception as e:
            print(f"Error fetching image {url}: {e}")
            pass
        return None

    def generate_image_calendar(self, year: int, month: int, events_data: dict[date, dict] = None) -> io.BytesIO:
        """
        Generates a stylish image of the calendar with events and avatars.
        events_data: Dict mapping date -> {'title': str, 'avatars': [url]}
        """
        if events_data is None:
            events_data = {}
            
        # Setup plot with premium aesthetic
        # Configure font for Japanese support (Windows default)
        plt.rcParams['font.family'] = 'MS Gothic'
        
        # Import OffsetImage for icons
        from matplotlib.offsetbox import OffsetImage, AnnotationBbox
        
        fig = plt.figure(figsize=(10, 9), dpi=100) # Increased height for logo
        ax = fig.add_subplot(111)
        ax.set_xlim(0, 7)
        ax.set_ylim(0, 6.5) # Extended Y limit for logo space
        ax.axis('off')
        
        # Color Palette
        BG_COLOR = '#Fdfdfd'
        HEADER_COLOR = '#4A4A4A' 
        DAY_TEXT_COLOR = '#333333'
        EVENT_BG_COLORS = ['#E3F2FD', '#F3E5F5', '#E8F5E9', '#FFF3E0'] # Pastel Blue, Purple, Green, Orange
        
        # Background
        fig.patch.set_facecolor(BG_COLOR)
        ax.set_facecolor(BG_COLOR)

        # Logo Text: "華麗なる居酒屋"
        plt.text(3.5, 6.2, "華麗なる居酒屋", fontsize=36, weight='bold', color='#D81B60', ha='center', va='bottom', fontname='MS Gothic')
        
        # Month Year Title
        month_name = calendar.month_name[month]
        plt.text(3.5, 5.8, f"{month_name} {year}", fontsize=20, weight='bold', color=HEADER_COLOR, ha='center', va='bottom')
        
        # Weekday Headers
        weekdays = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
        for i, day_name in enumerate(weekdays):
            color = '#E57373' if i == 0 else '#64B5F6' if i == 6 else '#757575'
            plt.text(i + 0.5, 5.5, day_name, ha='center', va='center', fontsize=12, weight='bold', color=color)

        # Draw Calendar Grid
        month_days = self.cal.monthdayscalendar(year, month)
        
        for r, week in enumerate(month_days):
            y_pos = 4.8 - r * 0.9  # Adjusted spacing
            
            for c, day in enumerate(week):
                if day == 0: continue
                
                x_pos = c
                current_date = date(year, month, day)
                cell_data = events_data.get(current_date, {})
                
                cell_events = cell_data.get('titles', [])
                cell_avatars = cell_data.get('avatars', [])
                
                # Draw Cell Background
                box_color = BG_COLOR
                if cell_events:
                    box_color = EVENT_BG_COLORS[day % len(EVENT_BG_COLORS)]
                
                # Using fancy box for styling
                fancy = FancyBboxPatch((x_pos + 0.05, y_pos + 0.05), 0.9, 0.85,
                                       boxstyle="round,pad=0.02", 
                                       ec="#EEEEEE", fc=box_color, zorder=1)
                ax.add_patch(fancy)

                # Day Number
                day_color = '#E57373' if c == 0 else '#64B5F6' if c == 6 else DAY_TEXT_COLOR
                plt.text(x_pos + 0.15, y_pos + 0.7, str(day), fontsize=14, weight='bold', color=day_color, ha='left', va='center', zorder=2)
                
                # Render Events (Japanese supported)
                if cell_events:
                    # Render Title (First event only to save space for icons)
                    event_title = cell_events[0]
                    disp_title = event_title
                    if len(disp_title) > 6:
                        disp_title = disp_title[:5] + ".."
                        
                    plt.text(x_pos + 0.5, y_pos + 0.6, disp_title, fontsize=10, color='#444444', ha='center', va='center', zorder=2, fontname='MS Gothic')
                    
                    # Render Avatars
                    if cell_avatars:
                        icon_count = len(cell_avatars)
                        max_icons = 3
                        
                        start_x = x_pos + 0.5 - ((min(icon_count, max_icons)-1) * 0.15) / 2
                        
                        for i, url in enumerate(cell_avatars[:max_icons]):
                            img = self.fetch_image(url)
                            if img:
                                imagebox = OffsetImage(img, zoom=0.15) # Zoom needs adjustment based on image size
                                imagebox.image.axes = ax
                                
                                ab = AnnotationBbox(imagebox, (start_x + i * 0.15, y_pos + 0.25),
                                                    frameon=False, pad=0)
                                ax.add_artist(ab)

        # Save to buffer
        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', dpi=100)
        buf.seek(0)
        plt.close(fig)
        
        return buf

    def generate_month_view(self, year: int, month: int, events: Optional[List[date]] = None) -> str:
        """
        Generates a text-based calendar view for a specific month.
        Highlights days with events if provided.
        """
        if events is None:
            event_days = set()
        else:
            event_days = {e.day for e in events if e.year == year and e.month == month}

        month_name = calendar.month_name[month]
        output = [f"**{month_name} {year}**"]
        output.append("Su Mo Tu We Th Fr Sa")

        month_days = self.cal.monthdayscalendar(year, month)
        
        for week in month_days:
            week_str = []
            for day in week:
                if day == 0:
                    week_str.append("  ")
                else:
                    day_str = f"{day:2}"
                    if day in event_days:
                        week_str.append(f"[{day_str.strip()}]")  # Highlight event days
                    else:
                        week_str.append(day_str)
            output.append(" ".join(week_str))
        
        return "```\\n" + "\\n".join(output) + "\\n```"

    def parse_dates(self, date_strings: List[str]) -> List[date]:
        """
        Parses a list of date strings (e.g., '10/1', '2023-11-05') into date objects.
        Assumes current year if year is missing.
        """
        parsed = []
        today = date.today()
        
        for ds in date_strings:
            ds = ds.strip()
            # Simple parser for demo purposes, can be expanded with dateutil
            try:
                if "/" in ds:
                    parts = ds.split("/")
                    if len(parts) == 2:
                        m, d = int(parts[0]), int(parts[1])
                        parsed.append(date(today.year, m, d))
                    elif len(parts) == 3:
                        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                        parsed.append(date(y, m, d))
                elif "-" in ds:
                    # ISO format yyyy-mm-dd or mm-dd
                    parts = ds.split("-")
                    if len(parts) == 2:
                        m, d = int(parts[0]), int(parts[1])
                        parsed.append(date(today.year, m, d))
                    elif len(parts) == 3:
                        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                        parsed.append(date(y, m, d))
            except ValueError:
                continue # Skip invalid dates
                
        return sorted(parsed)

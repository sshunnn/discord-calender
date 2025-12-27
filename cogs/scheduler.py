import discord
from discord.ext import commands
from discord.commands import slash_command, Option
from utils.calendar_utils import CalendarUtils
from datetime import date
import calendar

# In-memory storage for demo purposes
# Structure: {message_id: {'title': str, 'dates': [date], 'votes': {user_id: {date: choice}}}}
events_db = {}

class DateButton(discord.ui.Button):
    def __init__(self, day: int, year: int, month: int):
        super().__init__(style=discord.ButtonStyle.secondary, label=str(day))
        self.day = day
        self.year = year
        self.month = month
        self.selected = False

    async def callback(self, interaction: discord.Interaction):
        # Toggle selection
        self.selected = not self.selected
        self.style = discord.ButtonStyle.success if self.selected else discord.ButtonStyle.secondary
        
        # Update view
        await interaction.response.edit_message(view=self.view)

class DateSelectionView(discord.ui.View):
    def __init__(self, year: int, month: int, title: str):
        super().__init__(timeout=300)
        self.year = year
        self.month = month
        self.title = title
        
        # Determine days in month
        cal = calendar.Calendar(firstweekday=6)
        month_days = cal.monthdayscalendar(year, month)
        
        # Limit to first 25 days/buttons for simplicity due to Discord limit? 
        # No, View can have max 25 items (5x5). A month has up to 31 days.
        # We need to handle this carefully. For demo, we might split or just show first 25 valid days?
        # Better approach: Just show first 25 days or split into pages if strict.
        # But user asked for efficiency. Let's try to fit or focus on "upcoming 2 weeks".
        # For this implementation, I will show days 1-25. (Limitation handling)
        # Actually, let's just make buttons for days that are >= today.
        
        today = date.today()
        count = 0
        for week in month_days:
            for day in week:
                if day == 0: continue
                # if date(year, month, day) < today: continue # Optional: filter past
                
                if count < 24: # Reserve one slot for "Done"
                    self.add_item(DateButton(day, year, month))
                    count += 1
        
        self.add_item(ConfirmDateButton(title))

class ConfirmDateButton(discord.ui.Button):
    def __init__(self, title: str):
        super().__init__(style=discord.ButtonStyle.primary, label="決定", row=4)
        self.title = title

    async def callback(self, interaction: discord.Interaction):
        # Gather selected dates
        selected_dates = []
        for child in self.view.children:
            if isinstance(child, DateButton) and child.selected:
                selected_dates.append(date(child.year, child.month, child.day))
        
        selected_dates.sort()
        
        if not selected_dates:
            await interaction.response.send_message("日程が選択されていません。", ephemeral=True)
            return

        # Create final Event Embed
        embed = discord.Embed(title=f"📅 {self.title}", description="以下の日程で調整します。\n回答ボタンを押してください。", color=discord.Color.blue())
        for d in selected_dates:
            embed.add_field(name=d.strftime("%Y/%m/%d"), value="集計中...", inline=False)
            
        await interaction.response.send_message(embed=embed)
        original_msg = await interaction.original_response()
        
        # Init DB
        events_db[original_msg.id] = {
            'title': self.title,
            'dates': selected_dates,
            'votes': {}
        }
        
        await original_msg.edit(view=AvailabilityView(self.title, selected_dates, original_msg.id))
        
        # Cleanup selection message
        self.view.disable_all_items()
        try:
            await interaction.message.edit(view=self.view)
        except discord.NotFound:
            pass # Message might be ephemeral and gone
        except Exception as e:
            print(f"Error disabling buttons: {e}")


class AvailabilitySelect(discord.ui.Select):
    def __init__(self, dates: list[date], vote_type: str):
        self.vote_type = vote_type # 'o' or 'tri'
        options = []
        for d in dates:
            options.append(discord.SelectOption(label=d.strftime("%m/%d"), value=d.isoformat()))
            
        placeholder = "空いている日時 (〇)" if vote_type == 'o' else "微妙な日時 (△)"
        
        super().__init__(
            placeholder=placeholder,
            min_values=0,
            max_values=len(options),
            options=options,
            custom_id=f"select_{vote_type}"
        )

    async def callback(self, interaction: discord.Interaction):
        # This callback handles partial updates, waiting for the "Submit" button
        # Just ack
        await interaction.response.defer()

class ResponseView(discord.ui.View):
    def __init__(self, title: str, dates: list[date], message_id: int):
        super().__init__()
        self.dates = dates
        self.message_id = message_id
        
        self.add_item(AvailabilitySelect(dates, 'o'))
        self.add_item(AvailabilitySelect(dates, 'tri'))
        self.add_item(SubmitResponseButton())

class SubmitResponseButton(discord.ui.Button):
    def __init__(self):
        super().__init__(style=discord.ButtonStyle.success, label="送信")

    async def callback(self, interaction: discord.Interaction):
        view: ResponseView = self.view
        user_id = interaction.user.id
        
        # Extract values
        o_dates = []
        tri_dates = []
        
        for item in view.children:
            if isinstance(item, AvailabilitySelect):
                if item.vote_type == 'o':
                    o_dates = item.values
                elif item.vote_type == 'tri':
                    tri_dates = item.values
        
        # Process votes
        # Default all to X
        votes = {}
        target_dates = events_db[view.message_id]['dates']
        
        for d in target_dates:
            iso = d.isoformat()
            if iso in o_dates: votes[d] = "bucket_o"
            elif iso in tri_dates: votes[d] = "bucket_tri"
            else: votes[d] = "bucket_x"
            
        if 'votes' not in events_db[view.message_id]:
             events_db[view.message_id]['votes'] = {}
        events_db[view.message_id]['votes'][user_id] = votes
        
        await self.update_embed(interaction, view.message_id)
        await interaction.response.send_message("回答を記録しました！", ephemeral=True)

    async def update_embed(self, interaction, message_id):
        event_data = events_db[message_id]
        dates = event_data['dates']
        votes = event_data['votes']

        # Tally
        tally = {d: {'o': 0, 'tri': 0, 'x': 0} for d in dates}
        for uid, user_votes in votes.items():
            for d, choice in user_votes.items():
                if choice == "bucket_o": tally[d]['o'] += 1
                elif choice == "bucket_tri": tally[d]['tri'] += 1
                elif choice == "bucket_x": tally[d]['x'] += 1
        
        # Determine best date
        best_date = None
        max_score = -1
        for d in dates:
            score = tally[d]['o'] * 2 + tally[d]['tri']
            if score > max_score:
                max_score = score
                best_date = d
        
        desc_lines = []
        for d in dates:
            o_count = tally[d]['o']
            tri_count = tally[d]['tri']
            x_count = tally[d]['x']
            line = f"**{d.strftime('%m/%d')}**: 🟢{o_count} 🟡{tri_count} 🔴{x_count}"
            if d == best_date and max_score > 0:
                line += " ⭐ **Best!**"
            desc_lines.append(line)
            
        # We need to fetch the original message to edit it
        # Since interaction is ephemeral or from the modal, we can't edit the original easily 
        # without searching or storing the channel/msg object.
        # But we have message_id. We need to fetch it.
        try:
             # This is a bit tricky from an interactive component not attached to the message directly
             # But the button that opened this view WAS attached.
             # Actually, we can pass the channel to fetch_message?
             pass
        except:
             pass
             
        # Re-fetch via bot cache or API
        channel = interaction.channel
        try:
            msg = await channel.fetch_message(message_id)
            embed = msg.embeds[0]
            embed.description = "\\n".join(desc_lines)
            embed.set_footer(text=f"回答者数: {len(votes)}")
            await msg.edit(embed=embed)
        except Exception as e:
            print(f"Failed to update original message: {e}")


class AvailabilityView(discord.ui.View):
    def __init__(self, title: str, dates: list[date], message_id: int):
        super().__init__(timeout=None) # Persistent view
        self.title = title
        self.dates = dates
        self.message_id = message_id

    @discord.ui.button(label="空き状況を入力 / 修正", style=discord.ButtonStyle.primary, custom_id="input_availability_v2")
    async def input_availability_callback(self, button, interaction):
        await interaction.response.send_message(
            f"**{self.title}** の予定を入力してください。",
            view=ResponseView(self.title, self.dates, self.message_id),
            ephemeral=True
        )

class Scheduler(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.cal_utils = CalendarUtils()

    @slash_command(name="schedule_new", description="カレンダーから選んで予定調整を作成します")
    async def schedule_new(
        self, 
        ctx: discord.ApplicationContext, 
        title: Option(str, "イベント名"),
        month_offset: Option(int, "何ヶ月後？ (0=今月)", default=0)
    ):
        today = date.today()
        # Calculate target month
        year = today.year
        month = today.month + month_offset
        
        while month > 12:
            month -= 12
            year += 1
            
        view = DateSelectionView(year, month, title)
        await ctx.respond(f"**{title}** の候補日を選んでください ({year}年{month}月):", view=view, ephemeral=True)

    @slash_command(name="calendar", description="カレンダー画像を生成して表示します")
    async def show_calendar(
        self, 
        ctx: discord.ApplicationContext,
        month_str: Option(str, "年月 (例: 2023-11)", required=False)
    ):
        today = date.today()
        year = today.year
        month = today.month
        
        if month_str:
            try:
                parts = month_str.split("-")
                if len(parts) == 2:
                    year = int(parts[0])
                    month = int(parts[1])
            except:
                await ctx.respond("形式が正しくありません。例: `2023-11`", ephemeral=True)
                return

        # Aggregate events for the month
        events_data = {} # {date: {'titles': [], 'avatars': []}}
        
        # Look through all events in DB
        for evt_id, evt_data in events_db.items():
            title = evt_data.get('title', 'Event')
            dates = evt_data.get('dates', [])
            votes = evt_data.get('votes', {})
            
            for d in dates:
                if d.year == year and d.month == month:
                    if d not in events_data:
                        events_data[d] = {'titles': [], 'avatars': []}
                    
                    if title not in events_data[d]['titles']:
                        events_data[d]['titles'].append(title)
                        
                    # Collect avatars for people who said 'o' (bucket_o) for this date
                    for uid, user_votes in votes.items():
                        if user_votes.get(d) == "bucket_o":
                            user = self.bot.get_user(uid)
                            if not user:
                                try:
                                    user = await self.bot.fetch_user(uid)
                                except:
                                    pass
                                    
                            if user and user.display_avatar:
                                url = user.display_avatar.url
                                if url not in events_data[d]['avatars']:
                                    events_data[d]['avatars'].append(url)

        # Generate Image with events
        try:
            buf = await self.bot.loop.run_in_executor(None, self.cal_utils.generate_image_calendar, year, month, events_data)
            file = discord.File(buf, filename="calendar.png")
            await ctx.respond(file=file)
        except Exception as e:
            print(f"Error generating calendar: {e}")
            import traceback
            traceback.print_exc()
            await ctx.respond(f"カレンダー生成中にエラーが発生しました: {e}", ephemeral=True)

def setup(bot):
    bot.add_cog(Scheduler(bot))

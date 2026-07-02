#!/usr/bin/env python3
"""
♠️ Ace Team - Simple Points Bot
"""

import discord
from discord.ext import commands
from discord.ui import Button, View
import random
import string
import sqlite3
from datetime import datetime

# ============================================
#  CONFIGURATION
# ============================================
TOKEN = "MTM4NDUwMDQ3MzQ1MjY5NTU2Mw.G6rmO4.LwGv4eLElcGIEPvtyZGSuZsROaOTcrurcOhNQU"

# ============================================
#  POINTS SYSTEM (بسيط)
# ============================================
VOICE_POINTS = 1        # نقطة لكل دقيقة صوت
MESSAGE_POINTS = 0.5    # نص نقطة لكل رسالة
INVITE_POINTS = 10      # 10 نقاط لكل دعوة

# ============================================
#  SHOP REWARDS
# ============================================
REWARDS = {
    "trial_1h": {"name": "🕐 تجربة ساعة", "points": 100, "duration_hours": 1},
    "trial_3h": {"name": "🕐 تجربة ٣ ساعات", "points": 250, "duration_hours": 3},
    "trial_12h": {"name": "🕛 تجربة ١٢ ساعة", "points": 800, "duration_hours": 12},
    "trial_24h": {"name": "📅 تجربة يوم كامل", "points": 1500, "duration_hours": 24},
    "trial_3d": {"name": "📅 تجربة ٣ أيام", "points": 4000, "duration_hours": 72},
    "trial_7d": {"name": "📅 تجربة أسبوع", "points": 8000, "duration_hours": 168},
}

# ============================================
#  DATABASE
# ============================================
class Database:
    def __init__(self):
        self.conn = sqlite3.connect('ace_points.db')
        self.cursor = self.conn.cursor()
        self.setup()
    
    def setup(self):
        self.cursor.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                username TEXT,
                points REAL DEFAULT 0,
                voice_minutes INTEGER DEFAULT 0,
                messages_count INTEGER DEFAULT 0,
                invites_count INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS trial_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT UNIQUE,
                type TEXT,
                duration_hours INTEGER,
                is_used BOOLEAN DEFAULT 0,
                used_by TEXT
            );
            CREATE TABLE IF NOT EXISTS invites (
                inviter_id TEXT,
                invited_id TEXT,
                bonus_given BOOLEAN DEFAULT 0
            );
        ''')
        self.conn.commit()
    
    def add_user(self, user_id, username):
        self.cursor.execute("INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)", (str(user_id), username))
        self.conn.commit()
    
    def add_points(self, user_id, points):
        self.cursor.execute("UPDATE users SET points = points + ? WHERE user_id = ?", (points, str(user_id)))
        self.conn.commit()
    
    def spend_points(self, user_id, points):
        self.cursor.execute("UPDATE users SET points = points - ? WHERE user_id = ?", (points, str(user_id)))
        self.conn.commit()
    
    def get_points(self, user_id):
        self.cursor.execute("SELECT points, voice_minutes, messages_count, invites_count FROM users WHERE user_id = ?", (str(user_id),))
        result = self.cursor.fetchone()
        return result if result else (0, 0, 0, 0)
    
    def get_top_users(self, limit=10):
        self.cursor.execute("SELECT user_id, username, points FROM users ORDER BY points DESC LIMIT ?", (limit,))
        return self.cursor.fetchall()
    
    def add_trial_key(self, key, key_type, duration_hours):
        self.cursor.execute("INSERT INTO trial_keys (key, type, duration_hours) VALUES (?, ?, ?)", (key, key_type, duration_hours))
        self.conn.commit()
    
    def get_available_key(self, key_type):
        self.cursor.execute("SELECT id, key FROM trial_keys WHERE type = ? AND is_used = 0 LIMIT 1", (key_type,))
        return self.cursor.fetchone()
    
    def mark_key_used(self, key_id, user_id):
        self.cursor.execute("UPDATE trial_keys SET is_used = 1, used_by = ? WHERE id = ?", (str(user_id), key_id))
        self.conn.commit()
    
    def get_available_keys_count(self):
        self.cursor.execute("SELECT type, COUNT(*) FROM trial_keys WHERE is_used = 0 GROUP BY type")
        return self.cursor.fetchall()
    
    def add_invite(self, inviter_id, invited_id):
        self.cursor.execute("INSERT INTO invites (inviter_id, invited_id) VALUES (?, ?)", (str(inviter_id), str(invited_id)))
        self.conn.commit()
    
    def give_invite_bonus(self, inviter_id):
        self.cursor.execute("SELECT COUNT(*) FROM invites WHERE inviter_id = ? AND bonus_given = 0", (str(inviter_id),))
        count = self.cursor.fetchone()[0]
        if count > 0:
            bonus = count * INVITE_POINTS
            self.add_points(inviter_id, bonus)
            self.cursor.execute("UPDATE invites SET bonus_given = 1 WHERE inviter_id = ?", (str(inviter_id),))
            self.conn.commit()
            return bonus
        return 0

db = Database()

# ============================================
#  BOT SETUP
# ============================================
intents = discord.Intents.all()
bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)

# ============================================
#  VOICE TRACKING
# ============================================
voice_sessions = {}

@bot.event
async def on_voice_state_update(member, before, after):
    user_id = str(member.id)
    if before.channel is None and after.channel is not None:
        voice_sessions[user_id] = {"joined_at": datetime.now()}
        db.add_user(user_id, member.name)
    elif before.channel is not None and after.channel is None:
        if user_id in voice_sessions:
            session = voice_sessions[user_id]
            duration = (datetime.now() - session["joined_at"]).total_seconds() / 60
            points = int(duration * VOICE_POINTS)
            if points > 0:
                db.add_points(user_id, points)
                db.cursor.execute("UPDATE users SET voice_minutes = voice_minutes + ? WHERE user_id = ?", (int(duration), user_id))
                db.conn.commit()
            del voice_sessions[user_id]

# ============================================
#  MESSAGE TRACKING
# ============================================
@bot.event
async def on_message(message):
    if message.author.bot:
        return
    user_id = str(message.author.id)
    db.add_user(user_id, message.author.name)
    db.add_points(user_id, MESSAGE_POINTS)
    db.cursor.execute("UPDATE users SET messages_count = messages_count + 1 WHERE user_id = ?", (user_id,))
    db.conn.commit()
    await bot.process_commands(message)

# ============================================
#  INVITE TRACKING
# ============================================
@bot.event
async def on_member_join(member):
    try:
        invites = await member.guild.invites()
        for invite in invites:
            if invite.inviter and invite.uses > 0:
                inviter_id = str(invite.inviter.id)
                db.add_user(inviter_id, invite.inviter.name)
                db.add_invite(inviter_id, str(member.id))
                bonus = db.give_invite_bonus(inviter_id)
                if bonus > 0:
                    channel = member.guild.system_channel
                    if channel:
                        await channel.send(f"🎁 **{invite.inviter.mention}** حصل على **{bonus} نقطة** مكافأة دعوة **{member.mention}**!")
    except:
        pass

# ============================================
#  BOT READY
# ============================================
@bot.event
async def on_ready():
    print(f"♠️ {bot.user} is online!")
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.playing, name="♠️ !متجر | !نقاطي"))

# ============================================
#  POINTS COMMAND
# ============================================
@bot.command(name="نقاطي")
async def my_points(ctx):
    points, voice_mins, msgs, invs = db.get_points(str(ctx.author.id))
    embed = discord.Embed(title=f"💰 **{ctx.author.display_name}'s Points**", color=0xe94560)
    embed.add_field(name="💎 النقاط", value=f"**{points:.0f}**", inline=True)
    embed.add_field(name="🎙️ دقائق الصوت", value=f"**{voice_mins}**", inline=True)
    embed.add_field(name="💬 الرسائل", value=f"**{msgs}**", inline=True)
    embed.add_field(name="📨 الدعوات", value=f"**{invs}**", inline=True)
    embed.set_thumbnail(url=ctx.author.avatar.url if ctx.author.avatar else ctx.author.default_avatar.url)
    embed.set_footer(text="♠️ Ace Team")
    await ctx.send(embed=embed)

# ============================================
#  TOP COMMAND
# ============================================
@bot.command(name="توب")
async def top_users(ctx):
    top = db.get_top_users(10)
    embed = discord.Embed(title="🏆 أفضل 10 مستخدمين", color=0xffd700)
    medals = ["🥇", "🥈", "🥉"] + ["📌"] * 7
    for i, (user_id, username, points) in enumerate(top):
        member = ctx.guild.get_member(int(user_id))
        name = member.mention if member else username
        embed.add_field(name=f"{medals[i]} #{i+1}", value=f"{name}: **{points:.0f}** نقطة", inline=False)
    embed.set_footer(text="♠️ Ace Team")
    await ctx.send(embed=embed)

# ============================================
#  SHOP COMMAND
# ============================================
@bot.command(name="متجر")
async def shop(ctx):
    embed = discord.Embed(title="🛒 متجر Ace Team", description="استبدل نقاطك بـ أكواد تجريبية!\n`!شراء <النوع>`", color=0xe94560)
    for key, reward in REWARDS.items():
        available = db.get_available_key(key)
        count = available[1] if available else 0
        embed.add_field(name=reward["name"], value=f"💎 **{reward['points']}** نقطة | ⏰ **{reward['duration_hours']}** ساعة | 📦 **{count}**", inline=False)
    embed.set_footer(text=f"♠️ نقاطك: {db.get_points(str(ctx.author.id))[0]:.0f}")
    await ctx.send(embed=embed)

# ============================================
#  BUY COMMAND
# ============================================
@bot.command(name="شراء")
async def buy_reward(ctx, reward_type: str = None):
    if reward_type not in REWARDS:
        await ctx.send("❌ نوع غير صالح! استخدم `!متجر` للمشاهدة")
        return
    
    reward = REWARDS[reward_type]
    user_points = db.get_points(str(ctx.author.id))[0]
    
    if user_points < reward["points"]:
        await ctx.send(f"❌ نقاط غير كافية! عندك **{user_points:.0f}** ومحتاج **{reward['points']}**")
        return
    
    key_data = db.get_available_key(reward_type)
    if not key_data:
        await ctx.send("😔 نفذت الكمية!")
        return
    
    db.spend_points(str(ctx.author.id), reward["points"])
    db.mark_key_used(key_data[0], str(ctx.author.id))
    
    try:
        await ctx.author.send(f"🎉 **تم الشراء!**\nالمنتج: {reward['name']}\nالكود: `{key_data[1]}`\nالمدة: {reward['duration_hours']} ساعة")
        await ctx.send("✅ تم الشراء! الكود اتبعتلك في الخاص 📩")
    except:
        await ctx.send(f"✅ تم الشراء! الكود: `{key_data[1]}`")

# ============================================
#  ADMIN COMMANDS
# ============================================
@bot.command(name="اضافة_كود")
@commands.has_permissions(administrator=True)
async def add_trial_key(ctx, reward_type: str, count: int = 1):
    if reward_type not in REWARDS:
        await ctx.send("❌ نوع غير صالح!")
        return
    reward = REWARDS[reward_type]
    keys = []
    for _ in range(count):
        key = f"ACE-{''.join(random.choices(string.ascii_uppercase + string.digits, k=4))}-{''.join(random.choices(string.ascii_uppercase + string.digits, k=4))}-{''.join(random.choices(string.ascii_uppercase + string.digits, k=4))}"
        db.add_trial_key(key, reward_type, reward["duration_hours"])
        keys.append(key)
    await ctx.send(f"✅ تمت إضافة **{count}** كود من نوع **{reward['name']}**\n" + "\n".join([f"`{k}`" for k in keys]))

@bot.command(name="مخزون")
@commands.has_permissions(administrator=True)
async def check_stock(ctx):
    stock = db.get_available_keys_count()
    if not stock:
        await ctx.send("لا يوجد أكواد متاحة!")
        return
    embed = discord.Embed(title="📦 مخزون الأكواد", color=0xe94560)
    for key_type, count in stock:
        reward = REWARDS.get(key_type, {"name": key_type})
        embed.add_field(name=reward["name"], value=f"📦 **{count}** كود", inline=True)
    await ctx.send(embed=embed)

@bot.command(name="مساعدة")
async def help_command(ctx):
    embed = discord.Embed(title="♠️ Ace Team - المساعدة", color=0xe94560)
    embed.add_field(name="👤 أوامر", value="`!نقاطي` - نقاطك\n`!توب` - الأعضاء\n`!متجر` - المتجر\n`!شراء <نوع>` - شراء كود", inline=False)
    embed.add_field(name="🔒 أدمن", value="`!اضافة_كود <نوع> <عدد>`\n`!مخزون`", inline=False)
    embed.set_footer(text="♠️ Ace Team")
    await ctx.send(embed=embed)

# ============================================
#  RUN BOT
# ============================================
if __name__ == "__main__":
    print("♠️ Ace Team Points Bot Starting...")
    bot.run(TOKEN)
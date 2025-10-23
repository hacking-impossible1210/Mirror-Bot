# Discord-Telegram Mirror Bot

A Python bot that mirrors Discord channel messages to Telegram users in real-time. When new users join the Telegram group, they automatically receive Discord data or a welcome message.

## Features

- 🔄 **Real-time Discord monitoring**: Captures all messages from a specified Discord channel
- 📱 **Telegram integration**: Sends Discord data or welcome messages to new Telegram users
- 💾 **Data persistence**: Stores Discord messages in JSON format
- 🤖 **Automatic new member handling**: No commands required for new members
- 🎯 **Clean workflow**: Discord messages if available, otherwise welcome message

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Tokens

Update `config.py` with your tokens:

```python
# Telegram Configuration
TELEGRAM_BOT_TOKEN = 'your_telegram_bot_token_here'
TELEGRAM_CHANNEL_ID = 'your_telegram_channel_id_'

# Discord Configuration
DISCORD_BOT_TOKEN = 'your_discord_bot_token_here'
DISCORD_CHANNEL_ID = 1430652769781551160
```

### 3. Run the Bot

```bash
python main.py
```

## How It Works

### New Member Workflow

```
User joins Telegram group
         ↓
Bot detects new member
         ↓
Check if Discord messages exist
         ↓
IF Discord messages exist:
    → Send ONLY Discord messages
ELSE:
    → Send ONLY Welcome message
```

### What New Members Receive

**When Discord messages exist:**
```
📨 **Latest Discord Messages for [Username]:**

👤 **Author** (2025-10-23 13:19:46)
💬 Message content here...

👤 **Author2** (2025-10-23 13:19:47)
💬 Another message content...
```

**When no Discord messages exist:**
```
🎉 Welcome [Username]!

You've joined our Discord-Telegram mirror channel.

📱 **About this bot:**
This bot mirrors messages from our Discord channel to Telegram users in real-time.

🔄 **What happens next:**
- You'll receive updates when new messages are posted in Discord
- All Discord activity is automatically synced here

💡 Use /help for available commands!
```

## File Structure

```
├── main.py              # Main entry point
├── discord_bot.py       # Discord bot implementation
├── telegram_bot.py      # Telegram bot implementation
├── config.py           # Configuration settings
├── requirements.txt    # Python dependencies
├── discord_data.json   # Stored Discord messages (auto-generated)
└── README.md          # This file
```

## Commands

### For Users:
- `/start` - Welcome message and bot introduction
- `/help` - Show available commands
- `/latest` - Get latest Discord messages
- `/welcome` - Send welcome message with Discord data

### For New Members:
- **Automatic**: Discord messages sent immediately upon joining
- **No commands needed**: Bot handles everything automatically

## Setup Instructions

### Discord Bot Setup:
1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Create a new application
3. Go to "Bot" section and create a bot
4. Copy the bot token
5. Enable "Message Content Intent" in Bot permissions
6. Invite bot to your Discord server

### Telegram Bot Setup:
1. Message [@BotFather](https://t.me/botfather) on Telegram
2. Use `/newbot` command to create your bot
3. Copy the bot token
4. Add bot to your Telegram group
5. Make bot an admin to detect new members

### Channel IDs:
- **Discord**: Right-click on channel → Copy ID (enable Developer Mode first)
- **Telegram**: Use [@userinfobot](https://t.me/userinfobot) to get channel ID

## Technical Details

- **Discord Bot**: Monitors channel in real-time, saves messages to JSON
- **Telegram Bot**: Handles new member detection and message sending
- **Data Storage**: JSON-based with automatic cleanup (last 100 messages)
- **Error Handling**: Graceful fallbacks and logging
- **Concurrent Operation**: Both bots run simultaneously

## Troubleshooting

### Common Issues:

1. **Bot not responding**: Check if tokens are correct
2. **Permission errors**: Ensure bot has proper permissions in Discord server
3. **Channel not found**: Verify channel IDs are correct
4. **Import errors**: Run `pip install -r requirements.txt`

### Debug Mode:
The bot includes built-in logging. Check console output for:
- New member detection
- Discord message capture
- Error messages

## Security Notes

- Keep your bot tokens secure
- Don't commit tokens to version control
- Use environment variables for production
- Regularly rotate bot tokens

## License

This project is open source and available under the MIT License.
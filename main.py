import asyncio
import signal
import sys
import threading
from discord_bot import start_discord_bot
from telegram_bot import start_telegram_bot
import config

class BotManager:
    def __init__(self):
        self.discord_task = None
        self.telegram_thread = None
        self.running = True
    
    def start_telegram_in_thread(self):
        """Start Telegram bot in a separate thread"""
        try:
            start_telegram_bot()
        except Exception as e:
            print(f"❌ Error in Telegram bot thread: {e}")
    
    async def start_bots(self):
        """Start both Discord and Telegram bots"""
        print("🚀 Starting Discord-Telegram Mirror Bot...")
        print("=" * 50)
        print(f"📱 Discord Channel ID: {config.DISCORD_CHANNEL_ID}")
        print(f"📱 Telegram Channel ID: {config.TELEGRAM_CHANNEL_ID}")
        print(f"💾 Data File: {config.DATA_FILE}")
        print("=" * 50)
        
        try:
            # Start Telegram bot in a separate thread
            self.telegram_thread = threading.Thread(target=self.start_telegram_in_thread, daemon=True)
            self.telegram_thread.start()
            
            # Start Discord bot in the main thread
            self.discord_task = asyncio.create_task(start_discord_bot())
            
            print("✅ Both bots started successfully!")
            print("📱 Discord bot is monitoring for messages...")
            print("🤖 Telegram bot is ready to receive commands...")
            print("🔍 Check console output for message activity")
            print("\nPress Ctrl+C to stop the bots")
            
            # Wait for Discord task
            await self.discord_task
            
        except KeyboardInterrupt:
            print("\n🛑 Shutting down bots...")
            await self.shutdown()
        except Exception as e:
            print(f"❌ Error running bots: {e}")
            await self.shutdown()
    
    async def shutdown(self):
        """Gracefully shutdown both bots"""
        self.running = False
        
        if self.discord_task and not self.discord_task.done():
            self.discord_task.cancel()
            try:
                await self.discord_task
            except asyncio.CancelledError:
                pass
        
        print("✅ Bots shutdown complete")

def signal_handler(signum, frame):
    """Handle Ctrl+C gracefully"""
    print("\n🛑 Received interrupt signal, shutting down...")
    sys.exit(0)

async def main():
    """Main function to run the bot manager"""
    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Create and start bot manager
    manager = BotManager()
    await manager.start_bots()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)

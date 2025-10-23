import discord
from discord.ext import commands
import json
import asyncio
import socket
import threading
from datetime import datetime
import config

class DiscordBot:
    def __init__(self):
        # Create intents with only necessary permissions
        intents = discord.Intents.default()
        intents.message_content = True  # Required to read message content
        intents.messages = True        # Required to receive messages
        
        self.bot = commands.Bot(command_prefix='!', intents=intents)
        self.channel_id = config.DISCORD_CHANNEL_ID
        self.data_file = config.DATA_FILE
        
        # Socket server for communication with Telegram bot
        self.socket_host = 'localhost'
        self.socket_port = 8888
        self.socket_server = None
        self.connected_telegram_bots = []
        
        # Store recent messages for socket access
        self.recent_messages = []
        self.messages_lock = threading.Lock()
        
        # Store the main event loop for async operations
        self.main_loop = None
        
        # Polling system for real-time message detection
        self.last_checked_message_id = None
        self.polling_interval = 10  # seconds
        self.polling_active = False
        
        self.setup_events()
        self.setup_socket_server()
    
    def setup_socket_server(self):
        """Setup socket server for communication with Telegram bot"""
        try:
            self.socket_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket_server.bind((self.socket_host, self.socket_port))
            self.socket_server.listen(5)
            
            # Start socket server in a separate thread
            socket_thread = threading.Thread(target=self.handle_socket_connections, daemon=True)
            socket_thread.start()
            
            print(f"🔌 Socket server started on {self.socket_host}:{self.socket_port}")
            
        except Exception as e:
            print(f"❌ Error setting up socket server: {e}")
    
    def handle_socket_connections(self):
        """Handle socket connections from Telegram bot"""
        while True:
            try:
                client_socket, address = self.socket_server.accept()
                print(f"📱 Telegram bot connected from {address}")
                
                # Handle the connection in a separate thread
                client_thread = threading.Thread(
                    target=self.handle_telegram_request, 
                    args=(client_socket,), 
                    daemon=True
                )
                client_thread.start()
                
            except Exception as e:
                print(f"❌ Error handling socket connection: {e}")
    
    def handle_telegram_request(self, client_socket):
        """Handle request from Telegram bot"""
        try:
            # Receive request from Telegram bot with larger buffer
            data = b""
            while True:
                try:
                    chunk = client_socket.recv(4096)  # Increased buffer size
                    if not chunk:
                        break
                    data += chunk
                    # Try to parse JSON to see if we have complete data
                    try:
                        json.loads(data.decode('utf-8'))
                        break  # Complete JSON received
                    except json.JSONDecodeError:
                        continue  # Need more data
                except Exception as e:
                    print(f"❌ Error receiving request data: {e}")
                    break
            
            if not data:
                print("❌ No request data received from Telegram bot")
                return
            
            try:
                request = json.loads(data.decode('utf-8'))
            except json.JSONDecodeError as e:
                print(f"❌ JSON decode error in request: {e}")
                print(f"📄 Request data length: {len(data)}")
                print(f"📄 Request preview: {data[:200]}...")
                return
            
            print(f"📨 Received request from Telegram bot: {request}")
            
            if request.get('type') == 'get_discord_messages':
                # Get REAL Discord messages directly from Discord channel
                try:
                    if self.main_loop is None:
                        raise Exception("Main event loop not available")
                    
                    # Schedule the async function in the main event loop
                    import asyncio
                    
                    future = asyncio.run_coroutine_threadsafe(
                        self.get_discord_messages(),
                        self.main_loop
                    )
                    messages = future.result(timeout=10)  # 10 second timeout
                    
                    print(f"📱 Fetched {len(messages)} REAL messages from Discord channel")
                    
                    response = {
                        'type': 'discord_messages',
                        'messages': messages,
                        'count': len(messages)
                    }
                    
                    # Send response in chunks if it's too large
                    response_json = json.dumps(response)
                    response_bytes = response_json.encode('utf-8')
                    
                    if len(response_bytes) > 4096:  # If response is large, send in chunks
                        print(f"📤 Sending large response ({len(response_bytes)} bytes) in chunks")
                        chunk_size = 4096
                        for i in range(0, len(response_bytes), chunk_size):
                            chunk = response_bytes[i:i + chunk_size]
                            client_socket.send(chunk)
                    else:
                        client_socket.send(response_bytes)
                    
                    print(f"📤 Sent {len(messages)} REAL Discord messages to Telegram bot")
                    
                except Exception as e:
                    print(f"❌ Error fetching messages from Discord: {e}")
                    import traceback
                    traceback.print_exc()
                    
                    error_response = {
                        'type': 'error',
                        'message': str(e),
                        'messages': [],
                        'count': 0
                    }
                    
                    # Send error response
                    error_json = json.dumps(error_response)
                    error_bytes = error_json.encode('utf-8')
                    client_socket.send(error_bytes)
            
        except Exception as e:
            print(f"❌ Error handling Telegram request: {e}")
        finally:
            client_socket.close()
    
    async def get_discord_messages(self):
        """Get REAL Discord messages directly from Discord channel"""
        try:
            # Ensure bot is ready
            if not self.bot.is_ready():
                await self.bot.wait_until_ready()
            
            # Get the channel by ID
            channel = self.bot.get_channel(self.channel_id)
            if channel is None:
                print(f"❌ Channel with ID {self.channel_id} not found")
                return []
            
            print(f"📱 Fetching messages from Discord channel: {channel.name}")
            print(f"📱 Channel ID: {channel.id}")
            print(f"🏠 Server: {channel.guild.name}")
            # Fetch message history from Discord channel
            messages = []
            async for message in channel.history(limit=50):
                # Convert Discord message to our format
                message_data = {
                    'id': str(message.id),
                    'author': {
                        'id': str(message.author.id),
                        'name': message.author.display_name,
                        'username': message.author.name,
                        'discriminator': message.author.discriminator
                    },
                    'content': message.content,
                    'timestamp': message.created_at.isoformat(),
                    'channel': {
                        'id': str(message.channel.id),
                        'name': message.channel.name
                    },
                    'attachments': [
                        {
                            'filename': att.filename,
                            'url': att.url,
                            'size': att.size
                        } for att in message.attachments
                    ],
                    'embeds': [
                        {
                            'title': embed.title,
                            'description': embed.description,
                            'url': embed.url,
                            'color': embed.color.value if embed.color else None
                        } for embed in message.embeds
                    ]
                }
                messages.append(message_data)
            
            print(f"✅ Fetched {len(messages)} REAL messages from Discord channel")
            return messages
            
        except Exception as e:
            print(f"❌ Error fetching Discord messages: {e}")
            return []
    
    async def test_discord_channel_access(self):
        """Test if we can access the Discord channel"""
        try:
            if not self.bot.is_ready():
                await self.bot.wait_until_ready()
            
            channel = self.bot.get_channel(self.channel_id)
            if channel is None:
                print(f"❌ Cannot access Discord channel {self.channel_id}")
                return False
            
            print(f"✅ Successfully connected to Discord channel: {channel.name}")
            print(f"📱 Channel ID: {channel.id}")
            print(f"🏠 Server: {channel.guild.name}")
            print(f"👥 Members: {len(channel.members) if hasattr(channel, 'members') else 'N/A'}")
            
            # Test fetching a few messages
            message_count = 0
            async for message in channel.history(limit=50):
                message_count += 1
                print(f"📨 Message {message_count}: {message.author.display_name} - {message.content[:50]}")
            
            print(f"✅ Successfully fetched {message_count} messages from Discord channel")
            return True
            
        except Exception as e:
            print(f"❌ Error testing Discord channel access: {e}")
            return False
    
    def setup_events(self):
        @self.bot.event
        async def on_ready():
            print(f'✅ Discord bot logged in as {self.bot.user}')
            print(f'📱 Monitoring channel ID: {self.channel_id}')
            print(f'🔍 Bot is ready and listening for messages...')
            
            # Show current status
            try:
                channel = self.bot.get_channel(self.channel_id)
                if channel:
                    print(f'📺 Channel found: {channel.name} in {channel.guild.name}')
                    print(f'👥 Channel members: {len(channel.members) if hasattr(channel, 'members') else 'N/A'}')
                    print(f'🔍 Channel type: {channel.type}')
                else:
                    print(f'❌ Channel not found! Check if bot has access to channel ID: {self.channel_id}')
                    print(f'🔧 Make sure the bot is in the server and has permission to view the channel')
            except Exception as e:
                print(f'⚠️  Could not get channel info: {e}')
            
            print('🚀 Ready to capture REAL Discord messages!')
            print('📝 Send a message in the Discord channel to test')
            print('=' * 60)
            
            # Store the main event loop for async operations
            import asyncio
            self.main_loop = asyncio.get_event_loop()
            
            # Test Discord channel access
            print('🧪 Testing Discord channel access...')
            asyncio.create_task(self.test_discord_channel_access())
            
            # Start polling system for real-time message detection
            print('🔄 Starting 10-second polling system for real-time message detection...')
            self.polling_active = True
            asyncio.create_task(self.start_message_polling())
        
        @self.bot.event
        async def on_message(self, message):
            # Ignore messages from the bot itself
            if message.author == self.bot.user:
                return
            
            # Only capture messages from the specified channel
            if message.channel.id == self.channel_id:
                print(f"📨 REAL MESSAGE CAPTURED from Discord!")
                print(f"📱 Channel: {message.channel.name} (ID: {message.channel.id})")
                print(f"👤 Author: {message.author.display_name} ({message.author.name})")
                print(f"💬 Content: {message.content}")
                print(f"⏰ Time: {message.created_at}")
                print(f"📎 Attachments: {len(message.attachments)}")
                print(f"🔗 Embeds: {len(message.embeds)}")
                print("=" * 60)
                
                # Save the message
                await self.save_discord_message(message)
                
                # Send real-time update to Telegram bot
                await self.send_realtime_update_to_telegram(message)
            else:
                print(f"🔍 Message from {message.author.display_name} in {message.channel.name} (ID: {message.channel.id}) - not monitoring this channel")
    
    async def save_discord_message(self, message):
        """Save Discord message data to JSON file"""
        try:
            # Create message data structure
            message_data = {
                'id': str(message.id),
                'author': {
                    'id': str(message.author.id),
                    'name': message.author.display_name,
                    'username': message.author.name,
                    'discriminator': message.author.discriminator
                },
                'content': message.content,
                'timestamp': message.created_at.isoformat(),
                'channel': {
                    'id': str(message.channel.id),
                    'name': message.channel.name
                },
                'attachments': [
                    {
                        'filename': att.filename,
                        'url': att.url,
                        'size': att.size
                    } for att in message.attachments
                ],
                'embeds': [
                    {
                        'title': embed.title,
                        'description': embed.description,
                        'url': embed.url,
                        'color': embed.color.value if embed.color else None
                    } for embed in message.embeds
                ]
            }
            
            # Load existing data
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                data = {'messages': []}
            
            # Add new message
            data['messages'].append(message_data)
            
            # Keep only last 100 messages to prevent file from growing too large
            if len(data['messages']) > 100:
                data['messages'] = data['messages'][-100:]
            
            # Save updated data
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            print(f"💾 Captured REAL Discord message from {message.author.display_name}: {message.content[:50]}{'...' if len(message.content) > 50 else ''}")
            print("✅ REAL Discord message captured successfully!")
            print("📱 Telegram bot will get REAL messages directly from Discord channel!")
            
        except Exception as e:
            print(f"❌ Error saving Discord message: {e}")
            import traceback
            traceback.print_exc()
    
    async def send_realtime_update_to_telegram(self, message):
        """Send real-time Discord message update to Telegram bot"""
        try:
            print(f"🚀 Sending real-time update to Telegram bot...")
            
            # Create message data structure for real-time update
            message_data = {
                'id': str(message.id),
                'author': {
                    'id': str(message.author.id),
                    'name': message.author.display_name,
                    'username': message.author.name,
                    'discriminator': message.author.discriminator
                },
                'content': message.content,
                'timestamp': message.created_at.isoformat(),
                'channel': {
                    'id': str(message.channel.id),
                    'name': message.channel.name
                },
                'attachments': [
                    {
                        'filename': att.filename,
                        'url': att.url,
                        'size': att.size
                    } for att in message.attachments
                ],
                'embeds': [
                    {
                        'title': embed.title,
                        'description': embed.description,
                        'url': embed.url,
                        'color': embed.color.value if embed.color else None,
                        'image': embed.image.url if embed.image else None,
                        'thumbnail': embed.thumbnail.url if embed.thumbnail else None
                    } for embed in message.embeds
                ]
            }
            
            # Send real-time update via socket to Telegram bot
            await self.send_socket_update_to_telegram(message_data)
            
        except Exception as e:
            print(f"❌ Error sending real-time update to Telegram: {e}")
            import traceback
            traceback.print_exc()
    
    async def send_socket_update_to_telegram(self, message_data):
        """Send socket update to Telegram bot for real-time message forwarding"""
        try:
            # Create socket connection to Telegram bot
            import socket
            import json
            
            client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client_socket.connect(('localhost', 8889))  # Different port for real-time updates
            
            # Send real-time update request
            request = {
                'type': 'realtime_discord_message',
                'message': message_data,
                'from': 'discord_bot'
            }
            
            client_socket.send(json.dumps(request).encode('utf-8'))
            print(f"📤 Sent real-time Discord message to Telegram bot")
            
            # Receive response
            response_data = client_socket.recv(1024).decode('utf-8')
            response = json.loads(response_data)
            
            client_socket.close()
            
            if response.get('ok'):
                print(f"✅ Real-time update sent successfully to {response.get('users_notified', 0)} users")
            else:
                print(f"❌ Failed to send real-time update: {response.get('error', 'Unknown error')}")
                
        except Exception as e:
            print(f"❌ Error sending socket update to Telegram bot: {e}")
            # Fallback: try to notify via file-based communication
            await self.save_realtime_message_for_telegram(message_data)
    
    async def save_realtime_message_for_telegram(self, message_data):
        """Save real-time message to file for Telegram bot to pick up"""
        try:
            realtime_file = 'realtime_messages.json'
            
            # Load existing real-time messages
            try:
                with open(realtime_file, 'r', encoding='utf-8') as f:
                    realtime_data = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                realtime_data = {'messages': []}
            
            # Add new real-time message
            realtime_data['messages'].append({
                'timestamp': message_data['timestamp'],
                'message': message_data,
                'processed': False
            })
            
            # Keep only last 50 real-time messages
            if len(realtime_data['messages']) > 50:
                realtime_data['messages'] = realtime_data['messages'][-50:]
            
            # Save updated real-time messages
            with open(realtime_file, 'w', encoding='utf-8') as f:
                json.dump(realtime_data, f, indent=2, ensure_ascii=False)
            
            print(f"💾 Saved real-time message to file for Telegram bot pickup")
            
        except Exception as e:
            print(f"❌ Error saving real-time message to file: {e}")
    
    async def start_message_polling(self):
        """Start polling for new Discord messages every 10 seconds"""
        try:
            print(f"🔄 Message polling started - checking every {self.polling_interval} seconds")
            
            while self.polling_active:
                try:
                    await self.check_for_new_messages()
                except Exception as e:
                    print(f"❌ Error in message polling: {e}")
                
                # Wait for the polling interval
                await asyncio.sleep(self.polling_interval)
                
        except Exception as e:
            print(f"❌ Error in message polling system: {e}")
    
    async def check_for_new_messages(self):
        """Check for new messages in the Discord channel"""
        try:
            if not self.bot.is_ready():
                return
            
            # Get the channel
            channel = self.bot.get_channel(self.channel_id)
            if channel is None:
                print(f"❌ Channel {self.channel_id} not found during polling")
                return
            
            # Get the latest message
            latest_message = None
            async for message in channel.history(limit=1):
                latest_message = message
                break
            
            if latest_message is None:
                return
            
            # Check if this is a new message
            if self.last_checked_message_id is None:
                # First time checking - set the current message as the last checked
                self.last_checked_message_id = latest_message.id
                print(f"🔍 Initial message ID set: {self.last_checked_message_id}")
                return
            
            # If we have a new message
            if latest_message.id != self.last_checked_message_id:
                print(f"🆕 NEW MESSAGE DETECTED via polling!")
                print(f"📱 Channel: {channel.name}")
                print(f"👤 Author: {latest_message.author.display_name}")
                print(f"💬 Content: {latest_message.content}")
                print(f"⏰ Time: {latest_message.created_at}")
                print(f"📎 Attachments: {len(latest_message.attachments)}")
                print(f"🔗 Embeds: {len(latest_message.embeds)}")
                print("=" * 60)
                
                # Save the message
                await self.save_discord_message(latest_message)
                
                # Send real-time update to Telegram bot
                await self.send_realtime_update_to_telegram(latest_message)
                
                # Update the last checked message ID
                self.last_checked_message_id = latest_message.id
                
        except Exception as e:
            print(f"❌ Error checking for new messages: {e}")
    
    async def start_bot(self):
        """Start the Discord bot"""
        try:
            print(f"🚀 Starting Discord bot...")
            print(f"🔑 Using token: {config.DISCORD_BOT_TOKEN[:20]}...")
            print(f"📱 Target channel ID: {self.channel_id}")
            await self.bot.start(config.DISCORD_BOT_TOKEN)
        except discord.LoginFailure:
            print("❌ Discord bot login failed! Check your bot token.")
        except discord.PrivilegedIntentsRequired:
            print("❌ Discord bot requires privileged intents!")
            print("🔧 Please enable the following in Discord Developer Portal:")
            print("   1. Go to https://discord.com/developers/applications/")
            print("   2. Select your bot application")
            print("   3. Go to 'Bot' section")
            print("   4. Enable 'Message Content Intent'")
            print("   5. Save changes and restart the bot")
        except discord.HTTPException as e:
            print(f"❌ Discord HTTP error: {e}")
        except Exception as e:
            print(f"❌ Error starting Discord bot: {e}")
            import traceback
            traceback.print_exc()

# Global instance for access from other modules
discord_bot_instance = None

async def start_discord_bot():
    """Start the Discord bot (to be called from main)"""
    global discord_bot_instance
    print("🤖 Initializing Discord bot...")
    discord_bot_instance = DiscordBot()
    print("✅ Discord bot initialized successfully")
    await discord_bot_instance.start_bot()

if __name__ == "__main__":
    asyncio.run(start_discord_bot())

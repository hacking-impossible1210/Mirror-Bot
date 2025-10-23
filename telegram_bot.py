import json
import os
import time
import requests
import socket
import threading
from datetime import datetime
import config

class SimpleTelegramBot:
    def __init__(self):
        self.bot_token = config.TELEGRAM_BOT_TOKEN
        self.channel_id = config.TELEGRAM_CHANNEL_ID
        self.data_file = config.DATA_FILE
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"
        self.last_update_id = 0
        
        # Socket connection to Discord bot
        self.discord_bot_host = 'localhost'
        self.discord_bot_port = 8888
        
        # Socket server for real-time updates from Discord bot
        self.realtime_socket_port = 8889
        self.realtime_socket_server = None
        self.subscribed_users = set()  # Track users who want real-time updates
        self.all_users = set()  # Track all users who have interacted with the bot
        
        # Setup real-time socket server
        self.setup_realtime_socket_server()
    
    def setup_realtime_socket_server(self):
        """Setup socket server for real-time updates from Discord bot"""
        try:
            self.realtime_socket_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.realtime_socket_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.realtime_socket_server.bind(('localhost', self.realtime_socket_port))
            self.realtime_socket_server.listen(5)
            
            # Start real-time socket server in a separate thread
            realtime_thread = threading.Thread(target=self.handle_realtime_connections, daemon=True)
            realtime_thread.start()
            
            print(f"🔌 Real-time socket server started on localhost:{self.realtime_socket_port}")
            
        except Exception as e:
            print(f"❌ Error setting up real-time socket server: {e}")
    
    def handle_realtime_connections(self):
        """Handle real-time socket connections from Discord bot"""
        while True:
            try:
                client_socket, address = self.realtime_socket_server.accept()
                print(f"📱 Discord bot connected for real-time updates from {address}")
                
                # Handle the connection in a separate thread
                client_thread = threading.Thread(
                    target=self.handle_realtime_request, 
                    args=(client_socket,), 
                    daemon=True
                )
                client_thread.start()
                
            except Exception as e:
                print(f"❌ Error handling real-time socket connection: {e}")
    
    def handle_realtime_request(self, client_socket):
        """Handle real-time request from Discord bot"""
        try:
            # Receive request from Discord bot with proper handling
            data = b""
            while True:
                try:
                    chunk = client_socket.recv(8192)  # Increased buffer size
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
                    print(f"❌ Error receiving real-time data: {e}")
                    break
            
            if not data:
                print("❌ No real-time data received from Discord bot")
                return
            
            try:
                request = json.loads(data.decode('utf-8'))
            except json.JSONDecodeError as e:
                print(f"❌ JSON decode error in real-time request: {e}")
                print(f"📄 Real-time data length: {len(data)}")
                print(f"📄 Real-time data preview: {data[:200]}...")
                return
            
            print(f"📨 Received real-time request from Discord bot: {request.get('type')}")
            
            if request.get('type') == 'realtime_discord_message':
                message_data = request.get('message', {})
                
                # Send real-time message to all subscribed users
                users_notified = self.send_realtime_message_to_users(message_data)
                
                response = {
                    'ok': True,
                    'users_notified': users_notified,
                    'message': 'Real-time message sent successfully'
                }
                
                # Send response
                response_json = json.dumps(response)
                response_bytes = response_json.encode('utf-8')
                client_socket.send(response_bytes)
                print(f"✅ Real-time message sent to {users_notified} users")
            
        except Exception as e:
            print(f"❌ Error handling real-time request: {e}")
            error_response = {
                'ok': False,
                'error': str(e)
            }
            try:
                error_json = json.dumps(error_response)
                error_bytes = error_json.encode('utf-8')
                client_socket.send(error_bytes)
            except Exception as send_error:
                print(f"❌ Error sending error response: {send_error}")
        finally:
            client_socket.close()
    
    def send_realtime_message_to_users(self, message_data):
        """Send real-time Discord message to all subscribed users as DMs"""
        try:
            users_notified = 0
            
            # Send to all users who have interacted with the bot
            target_users = self.subscribed_users if self.subscribed_users else self.all_users
            
            if not target_users:
                print("📭 No users to send real-time updates to")
                return 0
            
            print(f"📊 Sending real-time message to {len(target_users)} users")
            
            author = message_data.get('author', {}).get('name', 'Unknown')
            content = message_data.get('content', '')
            timestamp = message_data.get('timestamp', '')
            attachments = message_data.get('attachments', [])
            embeds = message_data.get('embeds', [])
            
            # Format timestamp
            if timestamp:
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    formatted_time = dt.strftime("%Y-%m-%d %H:%M:%S")
                except:
                    formatted_time = timestamp
            else:
                formatted_time = "Unknown time"
            
            print(f"🚀 Sending real-time message from {author} to {len(target_users)} users")
            
            # Send to each target user
            for user_id in target_users.copy():  # Use copy to avoid modification during iteration
                try:
                    # Check for image attachments first
                    image_attachments = []
                    non_image_attachments = []
                    
                    for attachment in attachments:
                        if self.is_image_file(attachment.get('filename', '')):
                            image_attachments.append(attachment)
                        else:
                            non_image_attachments.append(attachment)
                    
                    # Check for image embeds
                    image_embeds = []
                    non_image_embeds = []
                    
                    for embed in embeds:
                        if embed.get('image') or embed.get('thumbnail'):
                            image_embeds.append(embed)
                        else:
                            non_image_embeds.append(embed)
                    
                    # Send the real-time message
                    if image_attachments or image_embeds:
                        # Send images as photos
                        for j, attachment in enumerate(image_attachments, 1):
                            attachment_info = f"Attachment {j}: {attachment.get('filename', 'Unknown')} ({attachment.get('size', 0)} bytes)"
                            photo_caption = self.format_photo_caption("NEW", author, formatted_time, content, attachment_info)
                            
                            result = self.send_photo(user_id, attachment.get('url', ''), photo_caption)
                            if result and result.get('ok'):
                                print(f"✅ Real-time photo sent to user {user_id}")
                            else:
                                # Send fallback text message
                                fallback_text = f"🆕 **NEW Discord Message**\n"
                                fallback_text += f"👤 **Author:** {author}\n"
                                fallback_text += f"⏰ **Time:** {formatted_time}\n"
                                fallback_text += f"💬 **Content:** {content}\n"
                                fallback_text += f"📎 **Image Attachment:** {attachment.get('filename', 'Unknown')} ({attachment.get('size', 0)} bytes)\n"
                                fallback_text += "─" * 30
                                self.send_message(user_id, fallback_text)
                        
                        for j, embed in enumerate(image_embeds, 1):
                            embed_info = f"Embed {j}: {embed.get('title', 'Untitled')}"
                            photo_caption = self.format_photo_caption("NEW", author, formatted_time, content, embed_info)
                            
                            image_url = embed.get('image') or embed.get('thumbnail')
                            if image_url:
                                self.send_photo(user_id, image_url, photo_caption)
                    else:
                        # Send regular text message
                        realtime_text = f"🆕 **NEW Discord Message**\n"
                        realtime_text += f"👤 **Author:** {author}\n"
                        realtime_text += f"⏰ **Time:** {formatted_time}\n"
                        realtime_text += f"💬 **Content:** {content}\n"
                        
                        if non_image_attachments:
                            realtime_text += f"📎 **Attachments:**\n"
                            for j, attachment in enumerate(non_image_attachments, 1):
                                realtime_text += f"   {j}. {attachment.get('filename', 'Unknown')} ({attachment.get('size', 0)} bytes)\n"
                                realtime_text += f"      🔗 {attachment.get('url', 'No URL')}\n"
                        
                        if non_image_embeds:
                            realtime_text += f"🔗 **Embeds:**\n"
                            for j, embed in enumerate(non_image_embeds, 1):
                                if embed.get('title'):
                                    realtime_text += f"   {j}. **{embed['title']}**\n"
                                if embed.get('description'):
                                    realtime_text += f"      📝 {embed['description']}\n"
                                if embed.get('url'):
                                    realtime_text += f"      🔗 {embed['url']}\n"
                        
                        realtime_text += "─" * 30
                        self.send_message(user_id, realtime_text)
                    
                    users_notified += 1
                    
                except Exception as e:
                    print(f"❌ Error sending real-time message to user {user_id}: {e}")
                    # Remove user from both lists if there's an error
                    self.subscribed_users.discard(user_id)
                    self.all_users.discard(user_id)
            
            return users_notified
            
        except Exception as e:
            print(f"❌ Error sending real-time messages to users: {e}")
            return 0
    
    def request_discord_messages(self):
        """Request Discord messages from Discord bot via socket"""
        try:
            # Create socket connection to Discord bot
            client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client_socket.connect((self.discord_bot_host, self.discord_bot_port))
            
            # Send request for Discord messages
            request = {
                'type': 'get_discord_messages',
                'from': 'telegram_bot'
            }
            
            client_socket.send(json.dumps(request).encode('utf-8'))
            print(f"📤 Sent request to Discord bot for messages")
            
            # Receive response with larger buffer and proper handling
            response_data = b""
            while True:
                try:
                    chunk = client_socket.recv(8192)  # Increased buffer size
                    if not chunk:
                        break
                    response_data += chunk
                    # Try to parse JSON to see if we have complete data
                    try:
                        json.loads(response_data.decode('utf-8'))
                        break  # Complete JSON received
                    except json.JSONDecodeError:
                        continue  # Need more data
                except Exception as e:
                    print(f"❌ Error receiving socket data: {e}")
                    break
            
            if not response_data:
                print("❌ No response data received from Discord bot")
                return []
            
            try:
                response = json.loads(response_data.decode('utf-8'))
            except json.JSONDecodeError as e:
                print(f"❌ JSON decode error: {e}")
                print(f"📄 Response data length: {len(response_data)}")
                print(f"📄 Response preview: {response_data[:200]}...")
                return []
            
            client_socket.close()
            
            print(f"📥 Received {response.get('count', 0)} Discord messages from Discord bot")
            return response.get('messages', [])
            
        except Exception as e:
            print(f"❌ Error requesting Discord messages: {e}")
            return []
    
    def send_message(self, chat_id, text, reply_markup=None):
        """Send a message to a chat"""
        url = f"{self.base_url}/sendMessage"
        data = {
            'chat_id': chat_id,
            'text': text,
            'parse_mode': 'Markdown'
        }
        if reply_markup:
            data['reply_markup'] = json.dumps(reply_markup)
        
        try:
            response = requests.post(url, data=data)
            return response.json()
        except Exception as e:
            print(f"Error sending message: {e}")
            return None
    
    def is_image_file(self, filename):
        """Check if a file is an image based on its extension"""
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff', '.svg'}
        return any(filename.lower().endswith(ext) for ext in image_extensions)
    
    def get_discord_image_urls(self, original_url):
        """Get multiple URL formats to try for Discord CDN images"""
        urls_to_try = [original_url]
        
        if 'cdn.discordapp.com' in original_url:
            # Try without query parameters
            clean_url = original_url.split('?')[0]
            if clean_url != original_url:
                urls_to_try.append(clean_url)
            
            # Try with different CDN endpoints
            if 'cdn.discordapp.com' in original_url:
                # Try media.discordapp.net as alternative
                alt_url = original_url.replace('cdn.discordapp.com', 'media.discordapp.net')
                urls_to_try.append(alt_url)
                if '?' in alt_url:
                    urls_to_try.append(alt_url.split('?')[0])
        
        return urls_to_try
    
    def escape_markdown(self, text):
        """Escape special characters for Markdown parsing"""
        if not text:
            return ""
        # Escape special Markdown characters
        escape_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
        for char in escape_chars:
            text = text.replace(char, f'\\{char}')
        return text
    
    def escape_html(self, text):
        """Escape special characters for HTML parsing"""
        if not text:
            return ""
        # Escape HTML special characters
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        return text
    
    def format_photo_caption(self, message_num, author, timestamp, content, attachment_info):
        """Format photo caption with simple text to avoid Markdown parsing issues"""
        caption = f"📋 Message {message_num}\n"
        caption += f"👤 Author: {author}\n"
        caption += f"⏰ Time: {timestamp}\n"
        caption += f"💬 Content: {content}\n"
        caption += f"📎 {attachment_info}"
        return caption
    
    def download_image(self, image_url):
        """Download image from URL and return as bytes"""
        urls_to_try = self.get_discord_image_urls(image_url)
        
        for i, url in enumerate(urls_to_try):
            try:
                print(f"📥 Downloading image (attempt {i+1}/{len(urls_to_try)}): {url[:50]}...")
                
                # Try with Discord-specific headers
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'Referer': 'https://discord.com/',
                    'Sec-Fetch-Dest': 'image',
                    'Sec-Fetch-Mode': 'no-cors',
                    'Sec-Fetch-Site': 'cross-site'
                }
                
                response = requests.get(url, headers=headers, timeout=30)
                response.raise_for_status()
                print(f"✅ Image downloaded successfully ({len(response.content)} bytes)")
                return response.content
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 404:
                    print(f"❌ Image not found (404) - URL may have expired: {url[:50]}...")
                else:
                    print(f"❌ HTTP error {e.response.status_code}: {url[:50]}...")
                if i == len(urls_to_try) - 1:  # Last attempt
                    print(f"❌ All download attempts failed - Discord CDN URLs may have expired")
                    return None
                continue
            except Exception as e:
                print(f"❌ Error downloading image from {url[:50]}...: {e}")
                if i == len(urls_to_try) - 1:  # Last attempt
                    print(f"❌ All download attempts failed")
                    return None
                continue
    
    def send_photo(self, chat_id, photo_url, caption=None):
        """Send a photo to a chat"""
        # First try to download the image
        image_data = self.download_image(photo_url)
        if not image_data:
            print(f"❌ Failed to download image, cannot send photo")
            return {'ok': False, 'error_code': 400, 'description': 'Failed to download image from Discord CDN'}
        
        # Send downloaded image data
        url = f"{self.base_url}/sendPhoto"
        files = {'photo': ('image.jpg', image_data, 'image/jpeg')}
        data = {'chat_id': chat_id}
        if caption:
            data['caption'] = caption
        
        try:
            print(f"📤 Sending photo to chat {chat_id}: {photo_url[:50]}...")
            response = requests.post(url, data=data, files=files)
            result = response.json()
            return result
        except Exception as e:
            print(f"❌ Error sending photo: {e}")
            return {'ok': False, 'error_code': 400, 'description': f'Error sending photo: {str(e)}'}
    
    def get_updates(self):
        """Get updates from Telegram"""
        url = f"{self.base_url}/getUpdates"
        params = {'offset': self.last_update_id + 1}
        
        try:
            response = requests.get(url, params=params)
            return response.json()
        except Exception as e:
            print(f"Error getting updates: {e}")
            return None
    
    def handle_new_member(self, message):
        """Handle new member joining the group"""
        if 'new_chat_members' not in message:
            return
        
        new_members = message['new_chat_members']
        chat_id = message['chat']['id']
        
        for member in new_members:
            user_id = member['id']
            username = member.get('first_name', 'User')
            
            print(f"🎉 New member joined: {username} (ID: {user_id})")
            
            # Track user and subscribe to real-time updates
            self.all_users.add(user_id)
            self.subscribed_users.add(user_id)
            print(f"✅ User {username} added to user list and subscribed to real-time Discord updates")
            
            # Send Discord data directly to the new member
            self.send_discord_data_to_new_member(user_id, username)
    
    def send_discord_data_to_new_member(self, user_id, username):
        """Send REAL Discord data to new member via socket communication"""
        try:
            print(f"🔌 Requesting Discord messages from Discord bot for new member {username}")
            
            # Request Discord messages from Discord bot via socket
            messages = self.request_discord_messages()
            
            if not messages:
                # No Discord messages - send welcome message
                print(f"❌ No Discord messages available for new member {username} - sending welcome message")
                self.send_welcome_message_to_new_member(user_id, username)
                return
            
            print(f"✅ Received {len(messages)} REAL Discord messages from Discord bot for {username}")
            
            # Send REAL Discord data as individual cards
            header = f"📨 **Latest REAL Discord Messages for {username}:**\n\n"
            self.send_message(user_id, header)
            
            # Send last 10 messages as individual cards
            recent_messages = messages[-10:]
            
            for i, msg in enumerate(recent_messages, 1):
                author = msg['author']['name']
                content = msg['content']
                timestamp = datetime.fromisoformat(msg['timestamp']).strftime("%Y-%m-%d %H:%M:%S")
                
                print(f"📋 Processing message {i}: {author} - {content[:30]}... - {len(msg.get('attachments', []))} attachments")
                
                # Check for image attachments first
                image_attachments = []
                non_image_attachments = []
                
                if msg.get('attachments'):
                    for attachment in msg['attachments']:
                        if self.is_image_file(attachment['filename']):
                            image_attachments.append(attachment)
                        else:
                            non_image_attachments.append(attachment)
                
                # Check for image embeds
                image_embeds = []
                non_image_embeds = []
                
                if msg.get('embeds'):
                    for embed in msg['embeds']:
                        # Check if embed has image URL
                        if embed.get('image') or embed.get('thumbnail'):
                            image_embeds.append(embed)
                        else:
                            non_image_embeds.append(embed)
                
                # Send the message card first
                if image_attachments or image_embeds:
                    print(f"🖼️ Processing message {i} with {len(image_attachments)} image attachments and {len(image_embeds)} image embeds")
                    # If there are images, send them as photos with captions
                    for j, attachment in enumerate(image_attachments, 1):
                        attachment_info = f"Attachment {j}: {attachment['filename']} ({attachment['size']} bytes)"
                        photo_caption = self.format_photo_caption(i, author, timestamp, content, attachment_info)
                        
                        print(f"📸 Sending photo for message {i}, attachment {j}: {attachment['filename']}")
                        
                        result = self.send_photo(user_id, attachment['url'], photo_caption)
                        if result and result.get('ok'):
                            print(f"✅ Photo sent successfully for message {i}")
                        else:
                            print(f"❌ Failed to send photo for message {i}: {result}")
                            print(f"🔄 Sending fallback text message for message {i}")
                            # Enhanced fallback: send as text message with better formatting
                            fallback_text = f"📋 Message {i}\n"
                            fallback_text += f"👤 Author: {author}\n"
                            fallback_text += f"⏰ Time: {timestamp}\n"
                            fallback_text += f"💬 Content: {content}\n"
                            fallback_text += f"📎 Image Attachment: {attachment['filename']} ({attachment['size']} bytes)\n"
                            fallback_text += f"⚠️ Note: Image URL may have expired (Discord CDN URLs have time-based access tokens)\n"
                            fallback_text += f"🔗 Original URL: {attachment['url']}\n"
                            fallback_text += "─" * 30
                            self.send_message(user_id, fallback_text)
                            print(f"✅ Fallback text message sent for message {i}")
                    
                    for j, embed in enumerate(image_embeds, 1):
                        embed_info = f"Embed {j}: {embed.get('title', 'Untitled')}"
                        photo_caption = self.format_photo_caption(i, author, timestamp, content, embed_info)
                        
                        # Use image URL from embed
                        image_url = embed.get('image') or embed.get('thumbnail')
                        if image_url:
                            self.send_photo(user_id, image_url, photo_caption)
                    
                    # Send additional info about non-image attachments and embeds
                    if non_image_attachments or non_image_embeds:
                        additional_info = f"📋 **Message {i} - Additional Files:**\n"
                        
                        if non_image_attachments:
                            additional_info += f"📎 **Non-Image Attachments:**\n"
                            for j, attachment in enumerate(non_image_attachments, 1):
                                additional_info += f"   {j}. {attachment['filename']} ({attachment['size']} bytes)\n"
                                additional_info += f"      🔗 {attachment['url']}\n"
                        
                        if non_image_embeds:
                            additional_info += f"🔗 **Non-Image Embeds:**\n"
                            for j, embed in enumerate(non_image_embeds, 1):
                                if embed.get('title'):
                                    additional_info += f"   {j}. **{embed['title']}**\n"
                                if embed.get('description'):
                                    additional_info += f"      📝 {embed['description']}\n"
                                if embed.get('url'):
                                    additional_info += f"      🔗 {embed['url']}\n"
                        
                        additional_info += "─" * 30
                        self.send_message(user_id, additional_info)
                else:
                    # No images, send regular message card
                    card = f"📋 **Message {i}**\n"
                    card += f"👤 **Author:** {author}\n"
                    card += f"⏰ **Time:** {timestamp}\n"
                    card += f"💬 **Content:** {content}\n"
                    
                    if msg.get('attachments'):
                        card += f"📎 **Attachments:**\n"
                        for j, attachment in enumerate(msg['attachments'], 1):
                            card += f"   {j}. {attachment['filename']} ({attachment['size']} bytes)\n"
                            card += f"      🔗 {attachment['url']}\n"
                    
                    if msg.get('embeds'):
                        card += f"🔗 **Embeds:**\n"
                        for j, embed in enumerate(msg['embeds'], 1):
                            if embed.get('title'):
                                card += f"   {j}. **{embed['title']}**\n"
                            if embed.get('description'):
                                card += f"      📝 {embed['description']}\n"
                            if embed.get('url'):
                                card += f"      🔗 {embed['url']}\n"
                            if embed.get('image'):
                                card += f"      🖼️ Image: {embed['image']}\n"
                            if embed.get('thumbnail'):
                                card += f"      🖼️ Thumbnail: {embed['thumbnail']}\n"
                    
                    card += "─" * 30
                    self.send_message(user_id, card)
            
            print(f"✅ Sent REAL Discord data to new member {username}")
            
        except Exception as e:
            print(f"❌ Error sending Discord data to new member {username}: {e}")
            # Send welcome message on error
            self.send_welcome_message_to_new_member(user_id, username)
    
    def send_welcome_message_to_new_member(self, user_id, username):
        """Send welcome message to new member when no Discord data is available"""
        welcome_text = f"""
🎉 Welcome {username}!

You've joined our Discord-Telegram mirror channel.

📱 **About this bot:**
This bot mirrors messages from our Discord channel to Telegram users in real-time.

🔄 **What happens next:**
- You'll receive updates when new messages are posted in Discord
- All Discord activity is automatically synced here
        """
        
        try:
            self.send_message(user_id, welcome_text)
            print(f"✅ Sent welcome message to new member {username}")
        except Exception as e:
            print(f"Error sending welcome message to {username}: {e}")
    
    def handle_message(self, message):
        """Handle incoming message"""
        # Check for new members first
        if 'new_chat_members' in message:
            self.handle_new_member(message)
            return
        
        # Handle regular text messages
        if 'text' not in message:
            return
        
        text = message['text']
        chat_id = message['chat']['id']
        user = message.get('from', {})
        username = user.get('first_name', 'User')
        
        # Track all users who interact with the bot
        self.all_users.add(chat_id)
        
        if text.startswith('/start'):
            welcome_text = f"""
🤖 Welcome to the Discord-Telegram Mirror Bot!

Hello {username}! 👋

This bot mirrors Discord channel messages to Telegram users.

Available commands:
/start - Show this welcome message
/help - Show help information
/latest - Get latest Discord messages
/welcome - Send welcome message with Discord data

🆕 Real-time Updates:
/subscribe - Get new Discord messages instantly
/status - Check your subscription status

The bot will automatically send you the latest Discord messages when you join the channel!
            """
            
            keyboard = {
                'inline_keyboard': [
                    [{'text': '📨 Get Latest Messages', 'callback_data': 'latest_messages'}],
                    [{'text': '❓ Help', 'callback_data': 'help'}]
                ]
            }
            
            self.send_message(chat_id, welcome_text, keyboard)
            
        elif text.startswith('/help'):
            help_text = """
📚 Bot Commands:

/start - Welcome message and bot introduction
/help - Show this help message
/latest - Get the latest Discord messages
/welcome - Send welcome message with Discord data

🆕 Real-time Commands:
/subscribe - Subscribe to real-time Discord updates
/unsubscribe - Unsubscribe from real-time updates
/status - Check your subscription status

🔄 How it works:
1. The bot monitors a Discord channel in real-time
2. When you join the Telegram channel, you'll receive a welcome message
3. You can request the latest Discord messages anytime
4. Subscribe to real-time updates to get new messages immediately
5. All Discord messages are stored and can be retrieved

💡 Tips:
- Use /subscribe to get new Discord messages instantly
- Use /latest to get recent Discord messages
- The bot automatically sends updates to new members
- All messages are stored with timestamps and author information
            """
            self.send_message(chat_id, help_text)
            
        elif text.startswith('/latest'):
            self.send_latest_messages(chat_id)
            
        elif text.startswith('/welcome'):
            self.send_welcome_message(chat_id, username)
            
        elif text.startswith('/subscribe'):
            # Track user and subscribe to real-time updates
            self.all_users.add(chat_id)
            self.subscribed_users.add(chat_id)
            self.send_message(chat_id, "✅ You're now subscribed to real-time Discord updates! You'll receive new messages immediately.")
            
        elif text.startswith('/unsubscribe'):
            # Unsubscribe user from real-time updates
            self.subscribed_users.discard(chat_id)
            self.send_message(chat_id, "❌ You've unsubscribed from real-time Discord updates.")
            
        elif text.startswith('/status'):
            # Show subscription status
            if chat_id in self.subscribed_users:
                status = "✅ Subscribed to real-time updates"
            else:
                status = "❌ Not subscribed to real-time updates"
            
            self.send_message(chat_id, f"📊 **Your Status:**\n{status}\n\nUse /subscribe to enable real-time updates")
            
        else:
            self.send_message(chat_id, "Use /help for available commands!")
    
    def send_latest_messages(self, chat_id):
        """Send latest REAL Discord messages via socket communication"""
        try:
            print(f"🔌 Requesting latest Discord messages from Discord bot")
            
            # Request Discord messages from Discord bot via socket
            messages = self.request_discord_messages()
            
            if not messages:
                self.send_message(chat_id, "❌ No Discord messages available.")
                return
            
            print(f"📊 Sending {len(messages)} REAL Discord messages to user")
            
            # Send header
            header = "📨 **Latest REAL Discord Messages:**\n\n"
            self.send_message(chat_id, header)
            
            # Send last 5 messages as individual cards
            recent_messages = messages[-5:]
            
            for i, msg in enumerate(recent_messages, 1):
                author = msg['author']['name']
                content = msg['content']
                timestamp = datetime.fromisoformat(msg['timestamp']).strftime("%Y-%m-%d %H:%M:%S")
                
                print(f"📋 Processing message {i}: {author} - {content[:30]}... - {len(msg.get('attachments', []))} attachments")
                
                # Check for image attachments first
                image_attachments = []
                non_image_attachments = []
                
                if msg.get('attachments'):
                    for attachment in msg['attachments']:
                        if self.is_image_file(attachment['filename']):
                            image_attachments.append(attachment)
                        else:
                            non_image_attachments.append(attachment)
                
                # Check for image embeds
                image_embeds = []
                non_image_embeds = []
                
                if msg.get('embeds'):
                    for embed in msg['embeds']:
                        # Check if embed has image URL
                        if embed.get('image') or embed.get('thumbnail'):
                            image_embeds.append(embed)
                        else:
                            non_image_embeds.append(embed)
                
                # Send the message card first
                if image_attachments or image_embeds:
                    print(f"🖼️ Processing message {i} with {len(image_attachments)} image attachments and {len(image_embeds)} image embeds")
                    # If there are images, send them as photos with captions
                    for j, attachment in enumerate(image_attachments, 1):
                        attachment_info = f"Attachment {j}: {attachment['filename']} ({attachment['size']} bytes)"
                        photo_caption = self.format_photo_caption(i, author, timestamp, content, attachment_info)
                        
                        print(f"📸 Sending photo for message {i}, attachment {j}: {attachment['filename']}")
                          
                        result = self.send_photo(chat_id, attachment['url'], photo_caption)
                        if result and result.get('ok'):
                            print(f"✅ Photo sent successfully for message {i}")
                        else:
                            print(f"❌ Failed to send photo for message {i}: {result}")
                            print(f"🔄 Sending fallback text message for message {i}")
                            # Enhanced fallback: send as text message with better formatting
                            fallback_text = f"📋 Message {i}\n"
                            fallback_text += f"👤 Author: {author}\n"
                            fallback_text += f"⏰ Time: {timestamp}\n"
                            fallback_text += f"💬 Content: {content}\n"
                            fallback_text += f"📎 Image Attachment: {attachment['filename']} ({attachment['size']} bytes)\n"
                            fallback_text += f"⚠️ Note: Image URL may have expired (Discord CDN URLs have time-based access tokens)\n"
                            fallback_text += f"🔗 Original URL: {attachment['url']}\n"
                            fallback_text += "─" * 30
                            self.send_message(chat_id, fallback_text)
                            print(f"✅ Fallback text message sent for message {i}")
                    
                    for j, embed in enumerate(image_embeds, 1):
                        embed_info = f"Embed {j}: {embed.get('title', 'Untitled')}"
                        photo_caption = self.format_photo_caption(i, author, timestamp, content, embed_info)
                        
                        # Use image URL from embed
                        image_url = embed.get('image') or embed.get('thumbnail')
                        if image_url:
                            self.send_photo(chat_id, image_url, photo_caption)
                    
                    # Send additional info about non-image attachments and embeds
                    if non_image_attachments or non_image_embeds:
                        additional_info = f"📋 **Message {i} - Additional Files:**\n"
                        
                        if non_image_attachments:
                            additional_info += f"📎 **Non-Image Attachments:**\n"
                            for j, attachment in enumerate(non_image_attachments, 1):
                                additional_info += f"   {j}. {attachment['filename']} ({attachment['size']} bytes)\n"
                                additional_info += f"      🔗 {attachment['url']}\n"
                        
                        if non_image_embeds:
                            additional_info += f"🔗 **Non-Image Embeds:**\n"
                            for j, embed in enumerate(non_image_embeds, 1):
                                if embed.get('title'):
                                    additional_info += f"   {j}. **{embed['title']}**\n"
                                if embed.get('description'):
                                    additional_info += f"      📝 {embed['description']}\n"
                                if embed.get('url'):
                                    additional_info += f"      🔗 {embed['url']}\n"
                        
                        additional_info += "─" * 30
                        self.send_message(chat_id, additional_info)
                else:
                    # No images, send regular message card
                    card = f"📋 **Message {i}**\n"
                    card += f"👤 **Author:** {author}\n"
                    card += f"⏰ **Time:** {timestamp}\n"
                    card += f"💬 **Content:** {content}\n"
                    
                    if msg.get('attachments'):
                        card += f"📎 **Attachments:**\n"
                        for j, attachment in enumerate(msg['attachments'], 1):
                            card += f"   {j}. {attachment['filename']} ({attachment['size']} bytes)\n"
                            card += f"      🔗 {attachment['url']}\n"
                    
                    if msg.get('embeds'):
                        card += f"🔗 **Embeds:**\n"
                        for j, embed in enumerate(msg['embeds'], 1):
                            if embed.get('title'):
                                card += f"   {j}. **{embed['title']}**\n"
                            if embed.get('description'):
                                card += f"      📝 {embed['description']}\n"
                            if embed.get('url'):
                                card += f"      🔗 {embed['url']}\n"
                            if embed.get('image'):
                                card += f"      🖼️ Image: {embed['image']}\n"
                            if embed.get('thumbnail'):
                                card += f"      🖼️ Thumbnail: {embed['thumbnail']}\n"
                    
                    card += "─" * 30
                    self.send_message(chat_id, card)
                
        except Exception as e:
            self.send_message(chat_id, f"❌ Error retrieving messages: {str(e)}")
    
    def send_welcome_message(self, chat_id, username):
        """Send welcome message with Discord data"""
        welcome_text = f"""
🎉 Welcome to our community, {username}!

You've joined the Discord-Telegram mirror channel. Here's what you need to know:

📱 **About this bot:**
This bot mirrors messages from our Discord channel to Telegram users in real-time.

🔄 **What happens next:**
- You'll receive updates when new messages are posted in Discord
- You can use /latest to get recent messages anytime
- All Discord activity is automatically synced here

📊 **Current Discord Activity:**
        """
        
        try:
            # Get latest Discord messages
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                messages = data.get('messages', [])
                if messages:
                    welcome_text += f"\n📈 **Recent Activity:** {len(messages)} messages captured"
                    
                    # Add last 3 messages
                    recent = messages[-3:]
                    welcome_text += "\n\n📨 **Latest Messages:**\n"
                    
                    for msg in recent:
                        author = msg['author']['name']
                        content = msg['content'][:100] + "..." if len(msg['content']) > 100 else msg['content']
                        timestamp = datetime.fromisoformat(msg['timestamp']).strftime("%m-%d %H:%M")
                        
                        welcome_text += f"• **{author}**: {content} ({timestamp})\n"
                else:
                    welcome_text += "\n📈 **Recent Activity:** No messages yet"
            else:
                welcome_text += "\n📈 **Recent Activity:** Starting fresh!"
            
            welcome_text += "\n\n💡 Use /help for more commands!"
            
            keyboard = {
                'inline_keyboard': [
                    [{'text': '📨 Get Latest Messages', 'callback_data': 'latest_messages'}],
                    [{'text': '❓ Help', 'callback_data': 'help'}]
                ]
            }
            
            self.send_message(chat_id, welcome_text, keyboard)
            
        except Exception as e:
            self.send_message(chat_id, f"Welcome! Use /help for commands. (Error loading data: {str(e)})")
    
    def send_to_new_member(self, user_id, username):
        """Send welcome message to new member"""
        try:
            welcome_text = f"""
🎉 Welcome to our community, {username}!

You've joined the Discord-Telegram mirror channel. Here's what you need to know:

📱 **About this bot:**
This bot mirrors messages from our Discord channel to Telegram users in real-time.

🔄 **What happens next:**
- You'll receive updates when new messages are posted in Discord
- You can use /latest to get recent messages anytime
- All Discord activity is automatically synced here

Use /help for available commands!
            """
            
            self.send_message(user_id, welcome_text)
            self.send_latest_to_user(user_id)
            
        except Exception as e:
            print(f"Error sending welcome message to {username}: {e}")
    
    def send_latest_to_user(self, user_id):
        """Send latest Discord messages to a specific user"""
        try:
            if not os.path.exists(self.data_file):
                return
            
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            messages = data.get('messages', [])
            if not messages:
                return
            
            # Send last 3 messages
            recent_messages = messages[-3:]
            
            response = "📨 **Latest Discord Messages:**\n\n"
            
            for msg in recent_messages:
                author = msg['author']['name']
                content = msg['content']
                timestamp = datetime.fromisoformat(msg['timestamp']).strftime("%Y-%m-%d %H:%M:%S")
                
                response += f"👤 **{author}** ({timestamp})\n"
                response += f"💬 {content}\n\n"
            
            self.send_message(user_id, response)
            
        except Exception as e:
            print(f"Error sending latest messages to user {user_id}: {e}")
    
    def start_polling(self):
        """Start polling for updates"""
        print("Starting Telegram bot polling...")
        print("🔍 Monitoring for new members and messages...")
        
        while True:
            try:
                updates = self.get_updates()
                if updates and updates.get('ok'):
                    for update in updates.get('result', []):
                        self.last_update_id = update['update_id']
                        
                        if 'message' in update:
                            message = update['message']
                            
                            # Check if it's a new member event
                            if 'new_chat_members' in message:
                                print("👥 New member detected!")
                                self.handle_new_member(message)
                            else:
                                # Handle regular messages
                                self.handle_message(message)
                                
                        elif 'callback_query' in update:
                            # Handle callback queries (button presses)
                            query = update['callback_query']
                            chat_id = query['message']['chat']['id']
                            
                            if query['data'] == 'latest_messages':
                                self.send_latest_messages(chat_id)
                            elif query['data'] == 'help':
                                self.send_message(chat_id, "Use /help for available commands!")
                
                time.sleep(1)  # Small delay to prevent spam
                
            except KeyboardInterrupt:
                print("\n🛑 Telegram bot stopped by user")
                break
            except Exception as e:
                print(f"Error in polling: {e}")
                time.sleep(5)  # Wait before retrying

# Global instance for access from other modules
telegram_bot_instance = None

def start_telegram_bot():
    """Start the Telegram bot (to be called from main)"""
    global telegram_bot_instance
    telegram_bot_instance = SimpleTelegramBot()
    telegram_bot_instance.start_polling()

if __name__ == "__main__":
    start_telegram_bot()

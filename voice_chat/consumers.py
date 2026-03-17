# voice_chat/consumers.py

import os, json, logging, asyncio, base64
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from .models import TTSConfiguration
from .db_utils import DatabaseQueryService
from openai import AsyncOpenAI
import websockets

logger = logging.getLogger(__name__)
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
REALTIME_URL = "wss://api.openai.com/v1/realtime?model=gpt-4o-realtime-preview-2024-12-17"

class VoiceConversationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        await self.accept()
        logger.info("Client WebSocket connected")
        await self.send_json({"type": "connection_established", "message": "Connected"})

        try:
            # 1) Handshake with OpenAI
            logger.info("Connecting to OpenAI Realtime API...")
            self.openai_ws = await websockets.connect(
                REALTIME_URL,
                additional_headers={
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                    "OpenAI-Beta": "realtime=v1"
                }
            )
            logger.info("Connected to OpenAI Realtime API")
            
            # 2) Initialize the session
            logger.info("Initializing OpenAI session...")
            config = await self.get_active_config()
            
            await self.openai_ws.send(json.dumps({
                "type":    "session.update",
                "session": {
                    "modalities":               ["audio", "text"],
                    "instructions":             "You are to act as a companion. Be understanding and empathic. Act like the user's friend as well as a therapist, capable of providing support and advice.",
                    "input_audio_format":       "pcm16",
                    "output_audio_format":      "pcm16",  # Changed from mp3 to pcm16
                    "input_audio_transcription": { "model": "whisper-1" },
                    "turn_detection":           { "type": "server_vad" }
                }
            }))
            logger.info("Session initialization sent")
            
            # 3) Start background listener
            self.listen_task = asyncio.create_task(self.listen_to_openai())
            logger.info("Started background listener for OpenAI")
            
            await self.send_json({"type": "openai_ready", "message": "Realtime session initialized"})
        except Exception as e:
            logger.error(f"OpenAI connect/init error: {e}")
            await self.send_json({"type": "error", "message": str(e)})

    async def disconnect(self, code):
        if hasattr(self, "listen_task"):
            self.listen_task.cancel()
        if hasattr(self, "openai_ws"):
            await self.openai_ws.close()
        logger.info(f"Disconnected: {code}")

    @database_sync_to_async
    def get_active_config(self):
        """Retrieve the currently active TTSConfiguration."""
        return TTSConfiguration.get_active_config()

    async def receive_json(self, content):
        """Handle incoming JSON messages from the client."""
        message_type = content.get('type', '')
        
        if message_type == 'start_conversation':
            await self.start_conversation()
        elif message_type == 'end_conversation':
            await self.end_conversation()
        elif message_type == 'new_conversation':
            await self.new_conversation()
        elif message_type == 'test_database':
            await self.test_database_connection()
        else:
            await self.send_json({
                'type': 'error',
                'message': f'Unknown message type: {message_type}'
            })

    async def receive(self, text_data=None, bytes_data=None):
        if bytes_data:
            try:
                # Forward audio data to OpenAI using the correct buffer method
                await self.openai_ws.send(json.dumps({
                    "type": "input_audio_buffer.append",
                    "audio": base64.b64encode(bytes_data).decode()
                }))
                
            except Exception as e:
                logger.exception(f"Error sending audio to OpenAI: {str(e)}")
                await self.send_json({
                    "type": "error",
                    "message": str(e)
                })

    async def listen_to_openai(self):
        """Listen for messages from OpenAI's Realtime API"""
        try:
            async for raw in self.openai_ws:
                msg = json.loads(raw)
                evt = msg.get("type", "")
                
                logger.info(f"Received from OpenAI: {evt}")
                
                if evt == "session.updated":
                    logger.info("Session configuration confirmed")
                
                elif evt == "conversation.item.input_audio_transcription.completed":
                    try:
                        await self.handle_message(msg)
                    except Exception as e:
                        logger.error(f"Error parsing transcription: {e}")
                
                elif evt == "conversation.item.created":
                    try:
                        # Simplified text extraction
                        if "content" in msg:
                            if isinstance(msg["content"], list) and len(msg["content"]) > 0:
                                txt = msg["content"][0].get("text", "")
                            else:
                                txt = str(msg["content"])
                        else:
                            txt = "Assistant response unavailable"
                            
                        await self.send_json({"type": "assistant_response", "text": txt})
                    except Exception as e:
                        logger.error(f"Error parsing response text: {e}")
                
                elif evt == "response.audio.delta":
                    try:
                        # Check for delta key
                        if "delta" not in msg:
                            logger.warning("Missing 'delta' key in audio message")
                            continue
                        
                        # Validate delta data
                        if not msg["delta"]:
                            logger.warning("Empty delta in audio message")
                            continue
                        
                        # Decode the base64 data
                        chunk = base64.b64decode(msg["delta"])
                        
                        # Only send non-empty chunks
                        if chunk and len(chunk) > 0:
                            # Send binary data to client
                            await self.send(bytes_data=chunk)
                        else:
                            logger.warning(f"Decoded empty audio data from base64 string of length {len(msg['delta'])}")
                    except Exception as e:
                        logger.error(f"Error processing audio delta: {e}")
                
                elif evt == "response.audio.done":
                    await self.send_json({"type": "audio_complete"})
                
                elif evt == "error":
                    err = msg.get("error", {}).get("message", "Unknown error")
                    logger.error(f"OpenAI error: {err}")
                    await self.send_json({"type": "openai_error", "message": err})
                
        except asyncio.CancelledError:
            return
        except Exception as e:
            logger.exception(f"Error listening to OpenAI: {str(e)}")

    async def handle_message(self, msg):
        if "transcript" in msg:
            txt = msg["transcript"]
        elif "input_audio_transcription" in msg:
            txt = msg["input_audio_transcription"]["text"]
        else:
            logger.warning(f"Unexpected transcription structure: {json.dumps(msg)}")
            txt = "Transcription unavailable"
            
        await self.send_json({"type": "transcription", "text": txt})
        
        # Check if this is a database query
        lower_text = txt.lower()
        is_db_query = any([
            "database" in lower_text,
            "query" in lower_text,
            "data for" in lower_text,
            "show me" in lower_text and ("records" in lower_text or "data" in lower_text),
            "how many" in lower_text,
            "search for" in lower_text,
            "find" in lower_text and ("records" in lower_text or "data" in lower_text),
        ])
        
        if is_db_query:
            # Handle as a database query
            await self.handle_database_query(txt)
            return True

    async def initialize_db_service(self):
        """Initialize the database query service"""
        api_key = os.environ.get('OPENAI_API_KEY') or OPENAI_API_KEY
        
        self.db_service = DatabaseQueryService(
            openai_client=AsyncOpenAI(api_key=api_key)
        )
        logger.info("Database query service initialized")

    async def handle_database_query(self, text):
        """Process a question as a database query"""
        try:
            # Initialize DB service if needed
            if not hasattr(self, 'db_service'):
                await self.initialize_db_service()
            
            # First, send a message that we're processing a database query
            await self.send_json({
                "type": "processing_db_query",
                "text": f"Querying database for: {text}"
            })
            
            # Query the database using natural language
            result = await self.db_service.query_from_natural_language(text)
            
            if result["success"]:
                # Send the text explanation
                await self.send_json({
                    "type": "assistant_response", 
                    "text": result["explanation"],
                    "is_db_query": True
                })
                
                # Generate speech for the explanation
                # We'll use OpenAI's existing speech generation from a response
                await self.openai_ws.send(json.dumps({
                    "type": "message",
                    "role": "assistant", 
                    "content": result["explanation"]
                }))
                
                return True
            else:
                # Handle query error
                error_msg = f"Sorry, I couldn't query the database: {result.get('error', 'Unknown error')}"
                await self.send_json({
                    "type": "assistant_response", 
                    "text": error_msg
                })
                
                # Generate speech for the error
                await self.openai_ws.send(json.dumps({
                    "type": "message",
                    "role": "assistant", 
                    "content": error_msg
                }))
                
                return True
        except Exception as e:
            logger.error(f"Error handling database query: {e}")
            await self.send_json({
                "type": "error",
                "message": f"Error processing database query: {str(e)}"
            })
            return True

    async def test_database_connection(self):
        """Test database connection and return schema info"""
        try:
            # Initialize DB service if needed
            if not hasattr(self, 'db_service'):
                await self.initialize_db_service()
                logger.info("DB service initialized")
                
            # Test connection
            logger.info("Testing database connection...")
            connection_result = await self.db_service.test_connection()
            logger.info(f"Connection test result: {connection_result}")
            
            if connection_result["success"]:
                # Get schema info as a test
                logger.info("Getting schema info...")
                schema_info = await self.db_service.get_schema_info()
                logger.info(f"Schema info: {schema_info}")
                
                tables = list(schema_info.keys())
                logger.info(f"Found tables: {tables}")
                
                # Send success message
                await self.send_json({
                    "type": "db_test_result",
                    "success": True,
                    "message": f"Database connection successful! Found {len(tables)} tables: {', '.join(tables)}"
                })
                return True
            else:
                # Send error
                logger.error(f"Database connection failed: {connection_result}")
                await self.send_json({
                    "type": "db_test_result",
                    "success": False,
                    "message": f"Database connection failed: {connection_result.get('error', 'Unknown error')}"
                })
                return False
        except Exception as e:
            logger.error(f"Error testing database connection: {e}", exc_info=True)
            await self.send_json({
                "type": "db_test_result",
                "success": False,
                "message": f"Error: {str(e)}"
            })
            return False

    async def test_direct_query(self):
        if not hasattr(self, 'db_service'):
            await self.initialize_db_service()
        
        result = await self.db_service.test_direct_query()
        logger.info(f"Direct query result: {result}")
        await self.send_json({
            "type": "db_test_result",
            "success": result["success"],
            "message": result.get("message", result.get("error", "Unknown error"))
        })

import logging
import json
import os
from django.db import connections
from channels.db import database_sync_to_async
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

class DatabaseQueryService:
    """Service to handle database queries from natural language"""
    
    def __init__(self, openai_client=None):
        """Initialize the database query service"""
        self.connection_name = 'default'  # Use Django's default DB connection
        api_key = os.environ.get('OPENAI_API_KEY')
        self.openai_client = openai_client or AsyncOpenAI(api_key=api_key)
    
    @database_sync_to_async
    def execute_query(self, query, params=None):
        """Execute a SQL query against the database"""
        try:
            with connections[self.connection_name].cursor() as cursor:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                
                # Get column names from cursor description
                if cursor.description:
                    columns = [col[0] for col in cursor.description]
                    # Fetch all rows as dictionaries
                    results = [dict(zip(columns, row)) for row in cursor.fetchall()]
                    return {"success": True, "data": results}
                # For non-select queries like INSERT, UPDATE, etc.
                return {"success": True, "affected_rows": cursor.rowcount}
                
        except Exception as e:
            logger.error(f"Database query error: {e}")
            return {"success": False, "error": str(e)}
    
    @database_sync_to_async
    def get_schema_info(self):
        """Get database schema information for all tables (temporary)"""
        try:
            with connections[self.connection_name].cursor() as cursor:
                # Get ALL tables for testing
                cursor.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema='public'
                """)
                
                tables = [row[0] for row in cursor.fetchall()]
                logger.info(f"All tables in database: {tables}")
                
                # Now continue with your normal filtering
                filtered_tables = [t for t in tables if t.startswith('voice_')]
                logger.info(f"Filtered tables (voice_ prefix): {filtered_tables}")
                
                schema_info = {}
                for table in filtered_tables:  # Use filtered tables
                    # Get columns for each table
                    cursor.execute(f"""
                        SELECT column_name, data_type
                        FROM information_schema.columns
                        WHERE table_schema='public' AND table_name='{table}'
                    """)
                    columns = [{"name": row[0], "type": row[1]} for row in cursor.fetchall()]
                    schema_info[table] = columns
                
                return schema_info
        except Exception as e:
            logger.error(f"Error fetching schema: {e}", exc_info=True)
            return {}
    
    @database_sync_to_async
    def test_connection(self):
        """Test the database connection"""
        try:
            with connections[self.connection_name].cursor() as cursor:
                cursor.execute("SELECT 1")
                return {"success": True, "message": "Database connection successful"}
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            return {"success": False, "error": str(e)}
    
    @database_sync_to_async
    def test_direct_query(self):
        """Test a direct SQL query to verify tables exist"""
        try:
            with connections[self.connection_name].cursor() as cursor:
                cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
                tables = [row[0] for row in cursor.fetchall()]
                
                # Try to query one of your expected tables
                voice_tables_exist = False
                for table in tables:
                    if table.startswith('voice_'):
                        voice_tables_exist = True
                        cursor.execute(f"SELECT COUNT(*) FROM {table}")
                        count = cursor.fetchone()[0]
                        return {"success": True, "message": f"Found table {table} with {count} records"}
                
                if not voice_tables_exist:
                    return {"success": False, "error": f"No voice_ tables found. Available tables: {tables}"}
                
        except Exception as e:
            logger.error(f"Direct query error: {e}", exc_info=True)
            return {"success": False, "error": str(e)}
    
    async def query_from_natural_language(self, question):
        """Convert natural language question to SQL and execute it"""
        try:
            # First test connection
            connection_test = await self.test_connection()
            if not connection_test["success"]:
                return connection_test
            
            # Get database schema
            schema_info = await self.get_schema_info()
            if not schema_info:
                return {"success": False, "error": "Could not retrieve database schema"}
            
            # Format schema info for the LLM prompt
            schema_text = ""
            for table, columns in schema_info.items():
                schema_text += f"Table: {table}\n"
                schema_text += "Columns:\n"
                for col in columns:
                    schema_text += f"  - {col['name']} ({col['type']})\n"
                schema_text += "\n"
            
            # Get SQL query from OpenAI
            response = await self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": 
                     f"You are an assistant that converts natural language questions into SQL queries. "
                     f"Based on the following database schema, generate a single SQL query to answer the user's question.\n\n"
                     f"DATABASE SCHEMA:\n{schema_text}\n\n"
                     f"Respond with ONLY the SQL query, nothing else. Make sure the SQL is valid and follows PostgreSQL syntax."
                    },
                    {"role": "user", "content": question}
                ],
                temperature=0.1
            )
            
            # Extract SQL query
            sql_query = response.choices[0].message.content.strip()
            logger.info(f"Generated SQL query: {sql_query}")
            
            # Execute query
            query_result = await self.execute_query(sql_query)
            
            # Format results using OpenAI
            if query_result["success"]:
                explain_response = await self.openai_client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": 
                         "You interpret SQL query results and explain them in a conversational way. "
                         "Your responses should be clear, informative, and easy to understand."
                        },
                        {"role": "user", "content": 
                         f"Question: {question}\n\n"
                         f"SQL Query: {sql_query}\n\n"
                         f"Query Results: {json.dumps(query_result['data'] if 'data' in query_result else query_result)}\n\n"
                         f"Please explain these results in a conversational way that answers the original question."
                        }
                    ]
                )
                
                explanation = explain_response.choices[0].message.content
                return {
                    "success": True,
                    "question": question,
                    "sql": sql_query,
                    "raw_results": query_result.get("data", []),
                    "explanation": explanation
                }
            else:
                return {
                    "success": False,
                    "error": query_result.get("error", "Unknown error"),
                    "sql": sql_query
                }
                
        except Exception as e:
            logger.error(f"Error in query_from_natural_language: {e}")
            return {"success": False, "error": str(e)}
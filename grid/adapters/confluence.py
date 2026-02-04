"""
Grid Framework - Confluence Adapter

Tools for managing Atlassian Confluence via REST API.
Covers spaces, pages, search, comments, attachments.
"""

from grid.adapters.base import BaseAdapter, grid_tool
from grid.core.config import BackendConfig
from grid.tools.registry import register_adapter


class ConfluenceAdapter(BaseAdapter):

    def adapter_name(self) -> str:
        return "Confluence"

    async def health_check(self) -> bool:
        try:
            await self._get("/wiki/rest/api/space", params={"limit": 1})
            return True
        except Exception:
            return False

    # ── Spaces ──

    @grid_tool(description="List all Confluence spaces with key, name, and type")
    async def list_spaces(self) -> dict:
        return await self._get("/wiki/rest/api/space", params={"limit": 50})

    @grid_tool(description="Get details of a specific space by its key")
    async def get_space(self, space_key: str) -> dict:
        """space_key: The space key (e.g. 'ENG', 'HR', 'DEVOPS')"""
        return await self._get(f"/wiki/rest/api/space/{space_key}",
                               params={"expand": "description.plain,homepage"})

    # ── Pages ──

    @grid_tool(description="Search for pages by title or content using CQL")
    async def search_pages(self, query: str) -> dict:
        """query: Search text or CQL query (e.g. 'type=page AND title~deployment')"""
        return await self._get("/wiki/rest/api/content/search",
                               params={"cql": query, "limit": 20})

    @grid_tool(description="Get a page's content by its ID, including body")
    async def get_page(self, page_id: str) -> dict:
        """page_id: The numeric page ID"""
        return await self._get(f"/wiki/rest/api/content/{page_id}",
                               params={"expand": "body.storage,version,space"})

    @grid_tool(description="Get all pages in a specific space")
    async def list_pages_in_space(self, space_key: str) -> dict:
        """space_key: The space key to list pages from"""
        return await self._get("/wiki/rest/api/content",
                               params={"spaceKey": space_key, "type": "page", "limit": 50})

    @grid_tool(description="Create a new page in a space")
    async def create_page(self, space_key: str, title: str, body_html: str) -> dict:
        """
        space_key: Target space key
        title: Page title
        body_html: Page content in HTML storage format
        """
        payload = {
            "type": "page",
            "title": title,
            "space": {"key": space_key},
            "body": {
                "storage": {
                    "value": body_html,
                    "representation": "storage"
                }
            }
        }
        return await self._post("/wiki/rest/api/content", json=payload)

    @grid_tool(description="Update an existing page's content")
    async def update_page(self, page_id: str, title: str, body_html: str, version_number: int) -> dict:
        """
        page_id: The page ID to update
        title: New or existing title
        body_html: Updated HTML content
        version_number: Current version + 1 (get from get_page)
        """
        payload = {
            "type": "page",
            "title": title,
            "version": {"number": version_number},
            "body": {
                "storage": {
                    "value": body_html,
                    "representation": "storage"
                }
            }
        }
        return await self._put(f"/wiki/rest/api/content/{page_id}", json=payload)

    @grid_tool(description="Delete a page by its ID")
    async def delete_page(self, page_id: str) -> dict:
        """page_id: The page ID to delete"""
        return await self._delete(f"/wiki/rest/api/content/{page_id}")

    # ── Comments ──

    @grid_tool(description="Get all comments on a page")
    async def get_comments(self, page_id: str) -> dict:
        """page_id: The page ID to get comments for"""
        return await self._get(f"/wiki/rest/api/content/{page_id}/child/comment",
                               params={"expand": "body.storage"})

    @grid_tool(description="Add a comment to a page")
    async def add_comment(self, page_id: str, comment_html: str) -> dict:
        """
        page_id: The page to comment on
        comment_html: Comment body in HTML
        """
        payload = {
            "type": "comment",
            "container": {"id": page_id, "type": "page"},
            "body": {
                "storage": {
                    "value": comment_html,
                    "representation": "storage"
                }
            }
        }
        return await self._post("/wiki/rest/api/content", json=payload)

    # ── Labels ──

    @grid_tool(description="Get labels on a page")
    async def get_labels(self, page_id: str) -> dict:
        """page_id: The page ID"""
        return await self._get(f"/wiki/rest/api/content/{page_id}/label")

    @grid_tool(description="Add a label to a page")
    async def add_label(self, page_id: str, label_name: str) -> dict:
        """
        page_id: The page ID
        label_name: Label text to add
        """
        return await self._post(f"/wiki/rest/api/content/{page_id}/label",
                                json=[{"prefix": "global", "name": label_name}])

    # ── User / Who's Online ──

    @grid_tool(description="Get current authenticated user info")
    async def current_user(self) -> dict:
        return await self._get("/wiki/rest/api/user/current")


register_adapter("confluence", ConfluenceAdapter)

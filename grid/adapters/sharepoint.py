"""
Grid Framework - SharePoint Adapter

Tools for managing SharePoint Online / On-Prem via REST API.
Covers sites, document libraries, lists, pages, and search.

Auth:
  - On-prem: NTLM (basic auth with domain\\user) or app registration
  - Online: OAuth bearer token (Azure AD app)
  - Both: Can use app-only tokens for service-to-service

The base_url should be your SharePoint site URL:
  - Online: https://contoso.sharepoint.com/sites/MySite
  - On-prem: https://sharepoint.local/sites/MySite
"""

from grid.adapters.base import BaseAdapter, grid_tool
from grid.core.config import BackendConfig
from grid.tools.registry import register_adapter


class SharePointAdapter(BaseAdapter):

    def adapter_name(self) -> str:
        return "SharePoint"

    @property
    def _api(self) -> str:
        """SharePoint REST API prefix."""
        return "/_api"

    async def initialize(self):
        await super().initialize()
        # SharePoint requires specific headers
        self.client.headers.update({
            "Accept": "application/json;odata=verbose",
            "Content-Type": "application/json;odata=verbose",
        })

    async def health_check(self) -> bool:
        try:
            await self._get(f"{self._api}/web")
            return True
        except Exception:
            return False

    # ── Site Info ──

    @grid_tool(description="Get information about the current SharePoint site")
    async def site_info(self) -> dict:
        return await self._get(f"{self._api}/web")

    @grid_tool(description="List all subsites under the current site")
    async def list_subsites(self) -> dict:
        return await self._get(f"{self._api}/web/webs")

    @grid_tool(description="Get the current user's profile information")
    async def current_user(self) -> dict:
        return await self._get(f"{self._api}/web/currentuser")

    # ── Document Libraries ──

    @grid_tool(description="List all document libraries in the site")
    async def list_libraries(self) -> dict:
        return await self._get(
            f"{self._api}/web/lists",
            params={"$filter": "BaseTemplate eq 101"}
        )

    @grid_tool(description="List files in a document library or folder")
    async def list_files(self, library_name: str, folder_path: str = "") -> dict:
        """
        library_name: Name of the document library (e.g. 'Documents', 'Shared Documents')
        folder_path: Subfolder path within the library (empty for root)
        """
        if folder_path:
            path = f"{self._api}/web/GetFolderByServerRelativeUrl('{library_name}/{folder_path}')/Files"
        else:
            path = f"{self._api}/web/GetFolderByServerRelativeUrl('{library_name}')/Files"
        return await self._get(path)

    @grid_tool(description="List folders in a document library or folder")
    async def list_folders(self, library_name: str, folder_path: str = "") -> dict:
        """
        library_name: Document library name
        folder_path: Subfolder path (empty for root)
        """
        if folder_path:
            path = f"{self._api}/web/GetFolderByServerRelativeUrl('{library_name}/{folder_path}')/Folders"
        else:
            path = f"{self._api}/web/GetFolderByServerRelativeUrl('{library_name}')/Folders"
        return await self._get(path)

    @grid_tool(description="Get metadata and properties of a specific file")
    async def get_file_info(self, file_path: str) -> dict:
        """file_path: Server-relative path to the file (e.g. '/sites/MySite/Documents/report.docx')"""
        return await self._get(
            f"{self._api}/web/GetFileByServerRelativeUrl('{file_path}')",
            params={"$expand": "Author,ModifiedBy,ListItemAllFields"}
        )

    @grid_tool(description="Create a new folder in a document library")
    async def create_folder(self, library_name: str, folder_name: str) -> dict:
        """
        library_name: Document library name
        folder_name: New folder name (can include path like 'Projects/2025')
        """
        payload = {
            "__metadata": {"type": "SP.Folder"},
            "ServerRelativeUrl": f"{library_name}/{folder_name}"
        }
        return await self._post(f"{self._api}/web/folders", json=payload)

    # ── Lists ──

    @grid_tool(description="List all SharePoint lists in the site")
    async def list_lists(self) -> dict:
        return await self._get(f"{self._api}/web/lists",
                               params={"$filter": "Hidden eq false"})

    @grid_tool(description="Get items from a SharePoint list")
    async def get_list_items(self, list_title: str, top: int = 50) -> dict:
        """
        list_title: Title of the list
        top: Maximum number of items to return (default 50)
        """
        return await self._get(
            f"{self._api}/web/lists/GetByTitle('{list_title}')/items",
            params={"$top": str(top)}
        )

    @grid_tool(description="Get a specific item from a list by ID")
    async def get_list_item(self, list_title: str, item_id: int) -> dict:
        """
        list_title: Title of the list
        item_id: Numeric ID of the item
        """
        return await self._get(
            f"{self._api}/web/lists/GetByTitle('{list_title}')/items({item_id})"
        )

    @grid_tool(description="Add a new item to a SharePoint list")
    async def add_list_item(self, list_title: str, fields: dict) -> dict:
        """
        list_title: Title of the target list
        fields: Dictionary of field name/value pairs to set
        """
        # Get the list item entity type
        list_info = await self._get(
            f"{self._api}/web/lists/GetByTitle('{list_title}')",
            params={"$select": "ListItemEntityTypeFullName"}
        )
        entity_type = list_info.get("d", {}).get("ListItemEntityTypeFullName",
                                                   "SP.Data.ListItem")
        payload = {"__metadata": {"type": entity_type}}
        payload.update(fields)
        return await self._post(
            f"{self._api}/web/lists/GetByTitle('{list_title}')/items",
            json=payload
        )

    @grid_tool(description="Get fields/columns defined on a list")
    async def get_list_fields(self, list_title: str) -> dict:
        """list_title: Title of the list"""
        return await self._get(
            f"{self._api}/web/lists/GetByTitle('{list_title}')/fields",
            params={"$filter": "Hidden eq false and ReadOnlyField eq false"}
        )

    # ── Search ──

    @grid_tool(description="Search across all SharePoint content (documents, pages, list items)")
    async def search(self, query: str) -> dict:
        """query: Search query text (supports KQL syntax)"""
        return await self._get(
            f"{self._api}/search/query",
            params={"querytext": f"'{query}'", "rowlimit": "20"}
        )

    @grid_tool(description="Search specifically for documents matching a query")
    async def search_documents(self, query: str, file_extension: str = "") -> dict:
        """
        query: Search text
        file_extension: Filter by file type (e.g. 'docx', 'pdf', 'xlsx')
        """
        kql = query
        if file_extension:
            kql = f"{query} FileExtension:{file_extension}"
        return await self._get(
            f"{self._api}/search/query",
            params={
                "querytext": f"'{kql}'",
                "rowlimit": "20",
                "selectproperties": "'Title,Path,Author,LastModifiedTime,Size'"
            }
        )

    # ── Pages (Modern) ──

    @grid_tool(description="List all site pages")
    async def list_pages(self) -> dict:
        return await self._get(f"{self._api}/sitepages/pages")

    @grid_tool(description="Get a specific site page by ID")
    async def get_page(self, page_id: int) -> dict:
        """page_id: Numeric page ID"""
        return await self._get(f"{self._api}/sitepages/pages({page_id})")

    # ── Permissions ──

    @grid_tool(description="Get the permission levels assigned to the site")
    async def get_site_permissions(self) -> dict:
        return await self._get(f"{self._api}/web/roleassignments",
                               params={"$expand": "Member,RoleDefinitionBindings"})

    # ── Content Types ──

    @grid_tool(description="List content types available on the site")
    async def list_content_types(self) -> dict:
        return await self._get(f"{self._api}/web/contenttypes")


register_adapter("sharepoint", SharePointAdapter)

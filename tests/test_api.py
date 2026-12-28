import asyncio
import unittest
import httpx

from weft.server import app


class WebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://127.0.0.1:8765",
            headers={"Content-Type": "text/plain"},
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_shell(self):
        r = await self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("frame-ancestors 'none'", r.headers["content-security-policy"])
        self.assertEqual((await self.client.get("/static/../LICENSE")).status_code, 404)
        self.assertEqual(
            (
                await self.client.get("/", headers={"Host": "invalid.example"})
            ).status_code,
            400,
        )

    async def test_analyze_and_path(self):
        sample = await self.client.get("/data/borders.csv")
        result = await self.client.post("/api/analyze", content=sample.content)
        self.assertEqual(len(result.json()["nodes"]), 49)
        self.assertEqual(len(result.json()["edges"]), 106)
        for target, expected in [("D", ["A", "B", "D"]), ("X", None)]:
            r = await self.client.post(
                "/api/path",
                params={"start": "A", "end": target},
                content="A B\nB D\nX Y",
            )
            self.assertEqual(r.json()["path"], expected)

    async def test_rejections(self):
        for headers, body, status in [
            ({"Origin": "https://untrusted.example"}, "a b", 403),
            ({"Content-Type": "application/json"}, "a b", 415),
            ({}, b"\xff", 422),
            ({}, "X,X", 422),
            ({}, "X" * 2000001, 413),
        ]:
            r = await self.client.post("/api/analyze", headers=headers, content=body)
            self.assertEqual(r.status_code, status)
        self.assertEqual(
            (await self.client.post("/api/analyze", content="A B")).status_code, 200
        )

    async def test_busy(self):
        started, release = asyncio.Event(), asyncio.Event()

        async def stream():
            started.set()
            await release.wait()
            yield b"A B"

        first = asyncio.create_task(self.client.post("/api/analyze", content=stream()))
        await asyncio.wait_for(started.wait(), timeout=2)
        try:
            second = await self.client.post("/api/analyze", content="B C")
            self.assertEqual(second.status_code, 429)
        finally:
            release.set()
            self.assertEqual((await first).status_code, 200)

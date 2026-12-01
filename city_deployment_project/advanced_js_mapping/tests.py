import json

from django.contrib.gis.geos import Point
from django.test import TestCase
from django.urls import reverse

from .models import AdvancedCity


class DeploymentSmokeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        AdvancedCity.objects.create(
            name="Dublin",
            country="Ireland",
            location=Point(-6.2603, 53.3498, srid=4326),
            population=592000,
        )

    def test_readiness_endpoint_reports_ready(self):
        response = self.client.get(reverse("ready"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ready"})

    def test_readiness_endpoint_rejects_post(self):
        response = self.client.post(reverse("ready"))
        self.assertEqual(response.status_code, 405)

    def test_map_page_renders(self):
        response = self.client.get(reverse("advanced_js_mapping:map"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "advanced_js_mapping/js/map-interface.js")

    def test_cities_api_lists_cities(self):
        response = self.client.get(reverse("advanced_js_mapping:cities_api"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Dublin", response.content.decode())

    def test_polygon_search_finds_city_inside_polygon(self):
        coordinates = [[-7, 53], [-5, 53], [-5, 54], [-7, 54], [-7, 53]]
        response = self.client.post(
            reverse("advanced_js_mapping:polygon_search"),
            data=json.dumps({"coordinates": coordinates}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Dublin", response.content.decode())

    def test_polygon_search_rejects_too_few_points(self):
        response = self.client.post(
            reverse("advanced_js_mapping:polygon_search"),
            data=json.dumps({"coordinates": [[0, 0], [1, 1]]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

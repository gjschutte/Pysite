import io
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Province, Route, RouteComment, RoutePhoto, Type

GPX = (
    '<?xml version="1.0"?><gpx version="1.1" creator="test" '
    'xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>{}</trkseg></trk></gpx>'
)
POINTS = '<trkpt lat="52.1" lon="5.9"/><trkpt lat="52.2" lon="6.0"/>'


class RouteTests(TestCase):
    def setUp(self):
        # Keep uploaded files out of the real media folder
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

        self.user = User.objects.create_user('hiker', password='secret')
        self.province = Province.objects.create(name='Gelderland')
        self.type = Type.objects.create(name='Klompenpad')

    def make_route(self, name, **kwargs):
        return Route.objects.create(
            name=name, author=self.user, length=10,
            province=self.province, type=self.type, **kwargs)

    def add_comment(self, route, date, score):
        RouteComment.objects.create(
            route=route, author=self.user, date=date, comment='Nice', score=score)

    def gpx_file(self, points):
        return SimpleUploadedFile('test.gpx', GPX.format(points).encode())

    def route_data(self, **kwargs):
        return {'name': 'New', 'length': 12, 'type': self.type.pk,
                'province': self.province.pk, **kwargs}

    def test_index_lists_commented_routes(self):
        self.make_route('No comments')
        a = self.make_route('A')
        b = self.make_route('B')
        self.add_comment(b, '2022-01-01', 6)
        self.add_comment(b, '2022-03-01', 7)
        self.add_comment(a, '2022-02-01', 9)

        response = self.client.get(reverse('index'))

        self.assertEqual(response.context['latest_routes'], [b, a])
        self.assertEqual(response.context['highest_routes'], [a, b])

    def test_detail_without_gpx(self):
        response = self.client.get(self.make_route('A').get_absolute_url())
        self.assertContains(response, 'No map available')

    def test_detail_with_gpx_without_points(self):
        route = self.make_route('A', gpx=self.gpx_file(''))
        self.assertContains(
            self.client.get(route.get_absolute_url()), 'No map available')

    def test_detail_with_gpx(self):
        route = self.make_route('A', gpx=self.gpx_file(POINTS))
        response = self.client.get(route.get_absolute_url())
        self.assertContains(response, 'L.polyline')
        self.assertNotContains(response, 'No map available')

    def test_create_route(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('route-create'), self.route_data())
        route = Route.objects.get(name='New')
        self.assertEqual(route.author, self.user)
        self.assertRedirects(response, route.get_absolute_url())

    def test_add_photo(self):
        route = self.make_route('A')
        image = io.BytesIO()
        Image.new('RGB', (10, 10)).save(image, 'JPEG')
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('add-image', args=[route.pk]),
            {'comment': 'View', 'image': SimpleUploadedFile('a.jpg', image.getvalue())})
        self.assertRedirects(response, route.get_absolute_url())
        self.assertEqual(RoutePhoto.objects.get().author, self.user)

    def test_photos_created_resized_and_ordered(self):
        route = self.make_route('A')
        for comment in ('B', 'A'):
            image = io.BytesIO()
            Image.new('RGB', (800, 1400)).save(image, 'JPEG')
            RoutePhoto.objects.create(
                route=route, author=self.user, comment=comment,
                image=SimpleUploadedFile('a.jpg', image.getvalue()))
        photos = list(route.routephoto_set.all())
        self.assertEqual([p.comment for p in photos], ['A', 'B'])
        with Image.open(photos[0].image.path) as img:
            self.assertEqual(img.size, (400, 700))

    def test_forms_require_login(self):
        route = self.make_route('A')
        for url in (reverse('route-create'), reverse('add-image', args=[route.pk])):
            for method in (self.client.get, self.client.post):
                self.assertRedirects(method(url), f"{reverse('login')}?next={url}")

"""
Tests shared by the admin logo libraries (see `test_logos` and
`test_notification_logos`).

A test module subclasses `LogoLibraryTests` (as `Test...`) and provides
the fixtures `libraries` (module scope, all libraries of the module) and
`library` (one of them).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO
from uuid import uuid4

from PIL import Image
import pytest

from tests.helpers import generate_token


ADMIN_BASE_URL = 'http://admin.acmecon.test/tournaments'
MULTIPART = 'multipart/form-data'


@dataclass(frozen=True)
class Library:
    segment: str
    noun: str
    get_assets: Callable
    in_use_message_start: str
    # `(party_id, admin, url_path) -> None`: let a tournament use the asset
    use_in_tournament: Callable


def _png() -> BytesIO:
    buffer = BytesIO()
    Image.new('RGB', (8, 8)).save(buffer, 'PNG')
    buffer.seek(0)
    return buffer


def _find_asset(library: Library, party_id, label: str):
    for asset in library.get_assets(party_id):
        if asset.label == label:
            return asset
    return None


def _upload(client, party_id, library: Library, label: str, **extra_data):
    return client.post(
        f'{ADMIN_BASE_URL}/for_party/{party_id}/logos/{library.segment}/upload',
        data={'file': (_png(), 'logo.png'), 'label': label, **extra_data},
        content_type=MULTIPART,
    )


class LogoLibraryTests:
    """The shared tests; a test module subclasses this as `Test...`."""

    @pytest.fixture(scope='module')
    def uploaded(self, tourney_admin_client, tourney_party, libraries):
        """Upload one asset per library; return them by URL segment."""
        assets = {}
        for library in libraries:
            label = f'Label {library.segment} {generate_token()}'
            _upload(tourney_admin_client, tourney_party.id, library, label)
            assets[library.segment] = _find_asset(
                library, tourney_party.id, label
            )
        return assets

    def test_upload_stores_asset(
        self, tourney_admin_client, tourney_party, pop_flashes, library
    ):
        label = f'Upload {generate_token()}'

        response = _upload(
            tourney_admin_client, tourney_party.id, library, label
        )

        assert response.status_code == 302
        assert response.location.endswith(
            f'/for_party/{tourney_party.id}/logos/{library.segment}'
        )
        assert pop_flashes(tourney_admin_client) == [
            f'{library.noun} wurde hochgeladen.'
        ]
        asset = _find_asset(library, tourney_party.id, label)
        assert asset is not None
        assert asset.party_id == tourney_party.id

    def test_index_lists_uploaded_asset(
        self, tourney_admin_client, tourney_party, uploaded, library
    ):
        response = tourney_admin_client.get(
            f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}/logos/{library.segment}'
        )

        assert response.status_code == 200
        assert uploaded[library.segment].label in response.get_data(
            as_text=True
        )

    def test_index_without_view_permission_is_forbidden(
        self, plain_admin_client, tourney_party, library
    ):
        response = plain_admin_client.get(
            f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}/logos/{library.segment}'
        )

        assert response.status_code == 403

    def test_upload_without_file_is_refused(
        self, tourney_admin_client, tourney_party, library
    ):
        response = tourney_admin_client.post(
            f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}/logos/{library.segment}/upload',
            data={'label': 'No File'},
            content_type=MULTIPART,
        )

        assert response.status_code == 200
        assert 'Bitte eine Datei auswählen.' in response.get_data(as_text=True)
        assert _find_asset(library, tourney_party.id, 'No File') is None

    def test_upload_of_non_image_is_refused(
        self, tourney_admin_client, tourney_party, library
    ):
        response = tourney_admin_client.post(
            f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}/logos/{library.segment}/upload',
            data={'file': (BytesIO(b'hello'), 'notes.txt'), 'label': 'Text'},
            content_type=MULTIPART,
        )

        assert response.status_code == 200
        assert (
            'Dieses Dateiformat wird nicht unterstützt.'
            in response.get_data(as_text=True)
        )
        assert _find_asset(library, tourney_party.id, 'Text') is None

    def test_upload_by_viewer_is_forbidden(
        self, tourney_viewer_client, tourney_party, library
    ):
        response = _upload(
            tourney_viewer_client, tourney_party.id, library, 'Viewer'
        )

        assert response.status_code == 403
        assert _find_asset(library, tourney_party.id, 'Viewer') is None

    def test_update_form_shows_label(
        self, tourney_admin_client, uploaded, library
    ):
        asset = uploaded[library.segment]

        response = tourney_admin_client.get(
            f'{ADMIN_BASE_URL}/logos/{library.segment}/{asset.id}/update'
        )

        assert response.status_code == 200
        assert asset.label in response.get_data(as_text=True)

    def test_update_form_of_unknown_asset_returns_404(
        self, tourney_admin_client, library
    ):
        response = tourney_admin_client.get(
            f'{ADMIN_BASE_URL}/logos/{library.segment}/{uuid4()}/update'
        )

        assert response.status_code == 404

    def test_rename(
        self,
        tourney_admin_client,
        tourney_party,
        uploaded,
        pop_flashes,
        library,
    ):
        asset = uploaded[library.segment]
        new_label = f'Renamed {generate_token()}'

        response = tourney_admin_client.post(
            f'{ADMIN_BASE_URL}/logos/{library.segment}/{asset.id}',
            data={'label': new_label, 'target_url': 'example.org'},
        )

        assert response.status_code == 302
        assert response.location.endswith(
            f'/for_party/{tourney_party.id}/logos/{library.segment}'
        )
        assert pop_flashes(tourney_admin_client) == [
            f'{library.noun} wurde umbenannt.'
        ]
        assert _find_asset(library, tourney_party.id, new_label) is not None

    def test_rename_without_label_shows_form_again(
        self, tourney_admin_client, uploaded, library
    ):
        asset = uploaded[library.segment]

        response = tourney_admin_client.post(
            f'{ADMIN_BASE_URL}/logos/{library.segment}/{asset.id}',
            data={'label': ''},
        )

        assert response.status_code == 200

    def test_rename_to_blank_label_is_refused(
        self, tourney_admin_client, uploaded, library
    ):
        asset = uploaded[library.segment]

        response = tourney_admin_client.post(
            f'{ADMIN_BASE_URL}/logos/{library.segment}/{asset.id}',
            data={'label': '   '},
        )

        assert response.status_code == 200
        assert 'leer sein' in response.get_data(as_text=True)

    def test_rename_of_unknown_asset_returns_404(
        self, tourney_admin_client, library
    ):
        response = tourney_admin_client.post(
            f'{ADMIN_BASE_URL}/logos/{library.segment}/{uuid4()}',
            data={'label': 'Ghost'},
        )

        assert response.status_code == 404

    def test_delete(
        self, tourney_admin_client, tourney_party, pop_flashes, library
    ):
        label = f'Doomed {generate_token()}'
        _upload(tourney_admin_client, tourney_party.id, library, label)
        pop_flashes(tourney_admin_client)
        asset = _find_asset(library, tourney_party.id, label)

        response = tourney_admin_client.post(
            f'{ADMIN_BASE_URL}/logos/{library.segment}/{asset.id}/delete'
        )

        assert response.status_code == 302
        assert response.location.endswith(
            f'/for_party/{tourney_party.id}/logos/{library.segment}'
        )
        assert pop_flashes(tourney_admin_client) == [
            f'{library.noun} wurde gelöscht.'
        ]
        assert _find_asset(library, tourney_party.id, label) is None

    def test_delete_of_unknown_asset_returns_404(
        self, tourney_admin_client, library
    ):
        response = tourney_admin_client.post(
            f'{ADMIN_BASE_URL}/logos/{library.segment}/{uuid4()}/delete'
        )

        assert response.status_code == 404

    def test_delete_of_asset_in_use_is_refused(
        self,
        tourney_admin_client,
        tourney_party,
        tourney_admin,
        pop_flashes,
        library,
    ):
        label = f'In Use {generate_token()}'
        _upload(tourney_admin_client, tourney_party.id, library, label)
        pop_flashes(tourney_admin_client)
        asset = _find_asset(library, tourney_party.id, label)
        library.use_in_tournament(
            tourney_party.id, tourney_admin, asset.url_path
        )

        response = tourney_admin_client.post(
            f'{ADMIN_BASE_URL}/logos/{library.segment}/{asset.id}/delete'
        )

        assert response.status_code == 302
        (message,) = pop_flashes(tourney_admin_client)
        assert message.startswith(library.in_use_message_start)
        assert _find_asset(library, tourney_party.id, label) is not None

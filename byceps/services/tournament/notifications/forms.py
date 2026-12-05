"""
byceps.services.tournament.notifications.forms
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import (
    BooleanField,
    PasswordField,
    SelectField,
    SelectMultipleField,
    StringField,
    TextAreaField,
)
from wtforms.validators import InputRequired, Length, Optional

from byceps.util.l10n import LocalizedForm


class WizardDetailsDiscordFormMixin:
    """Discord forum fields of the details step of the creation wizard."""

    discord_enabled = BooleanField(lazy_gettext('Discord forum enabled'))
    forum_channel_id = StringField(
        lazy_gettext('Forum channel ID'),
        validators=[Optional(), Length(max=120)],
    )
    discord_forum_image_url = SelectField(
        lazy_gettext('Discord forum image'),
        validators=[Optional()],
        choices=[('', '-')],
    )
    applied_tag_ids = StringField(
        lazy_gettext('Forum tag IDs (comma-separated)'),
        validators=[Optional(), Length(max=500)],
    )
    event_mask = SelectMultipleField(
        lazy_gettext('Discord forum events'),
        choices=[],
        coerce=str,
    )

    def set_discord_forum_image_choices(
        self, image_choices: list[tuple[str, str]]
    ) -> None:
        choices = [('', '-')]
        choices.extend(image_choices)
        self.discord_forum_image_url.choices = choices


class DiscordConfigForm(LocalizedForm):
    discord_enabled = BooleanField(lazy_gettext('Discord forum enabled'))
    forum_channel_id = StringField(
        lazy_gettext('Forum channel ID'),
        validators=[Optional(), Length(max=120)],
    )
    discord_forum_image_url = SelectField(
        lazy_gettext('Discord forum image'),
        validators=[Optional()],
        choices=[],
    )
    applied_tag_ids = StringField(
        lazy_gettext('Forum tag IDs (comma-separated)'),
        validators=[Optional(), Length(max=500)],
    )
    event_mask = SelectMultipleField(
        lazy_gettext('Discord forum events'),
        choices=[],
        coerce=str,
    )
    discord_dm_enabled = BooleanField(lazy_gettext('Discord DMs enabled'))
    discord_dm_event_mask = SelectMultipleField(
        lazy_gettext('Discord DM events'),
        choices=[],
        coerce=str,
    )


class BrowserPushConfigForm(LocalizedForm):
    enabled = BooleanField(lazy_gettext('Browser notifications enabled'))


class DiscordDmConfigForm(LocalizedForm):
    enabled = BooleanField(lazy_gettext('Discord direct messages enabled'))
    application_id = StringField(
        lazy_gettext('Application ID'),
        validators=[Optional(), Length(max=120)],
    )
    bot_token = PasswordField(
        lazy_gettext('Bot Token'), validators=[Optional(), Length(max=500)]
    )
    default_event_mask = StringField(
        lazy_gettext('Default events (comma-separated)'),
        validators=[Optional(), Length(max=500)],
    )


class TournamentNotificationSendForm(LocalizedForm):
    title = StringField(
        lazy_gettext('Title'),
        validators=[InputRequired(), Length(max=120)],
    )
    body = TextAreaField(
        lazy_gettext('Message'),
        validators=[InputRequired(), Length(max=500)],
    )
    target_url = StringField(
        lazy_gettext('Target URL'),
        validators=[Optional(), Length(max=500)],
    )

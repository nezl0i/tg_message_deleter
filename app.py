import asyncio
import logging
from logger_config import _setup_logging
from datetime import datetime, date, time, timedelta, timezone
from settings import Settings
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.tl.custom.message import Message


class TelegramTopicMessageDeleter:
    def __init__(self):
        self.settings = Settings()
        self.tz = timezone(timedelta(hours=self.settings.tg_timezone_offset))
        self.client = TelegramClient(
            self.settings.tg_session_name,
            self.settings.tg_api_id,
            self.settings.tg_api_hash,
        )
        _setup_logging()
        self.logger = logging.getLogger(__name__)

    async def __aenter__(self):
        await self.client.connect()
        self.logger.info("Успешно подключились к Telegram")

        if not await self.client.is_user_authorized():
            await self._interactive_login()

        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.client.disconnect()

    async def _interactive_login(self) -> None:
        phone = input("Введите номер телефона в международном формате (+79991234567): ").strip()
        await self.client.send_code_request(phone)

        code = input("Введите код из Telegram: ").strip()

        try:
            await self.client.sign_in(phone=phone, code=code)
        except SessionPasswordNeededError:
            password = input("Введите пароль 2FA: ").strip()
            await self.client.sign_in(password=password)

        if not await self.client.is_user_authorized():
            raise RuntimeError("Не удалось авторизовать Telegram-клиент.")

        self.logger.info("Авторизация выполнена успешно.")

    def _range_bounds(self, start_date: date, end_date: date) -> tuple[datetime, datetime]:
        start_dt = datetime.combine(start_date, time.min, tzinfo=self.tz)
        end_dt = datetime.combine(end_date, time.min, tzinfo=self.tz) + timedelta(days=1)
        return start_dt, end_dt

    async def collect_messages_for_date_range_in_topic(
        self,
        chat: str | int,
        topic_id: int,
        start_date: date,
        end_date: date,
    ) -> list[Message]:
        start_dt, end_dt = self._range_bounds(start_date, end_date)
        matched: list[Message] = []

        async for message in self.client.iter_messages(
            chat,
            limit=None,
            reply_to=topic_id,
        ):
            if message.date is None:
                continue

            msg_dt = message.date
            if msg_dt.tzinfo is None:
                msg_dt = msg_dt.replace(tzinfo=timezone.utc)

            msg_dt_local = msg_dt.astimezone(self.tz)

            if start_dt <= msg_dt_local < end_dt:
                matched.append(message)

        return matched

    async def print_messages(self, messages: list[Message]) -> None:
        if not messages:
            self.logger.info("Сообщения для удаления не найдены.")
            return

        print("Сообщения, которые будут удалены:")
        print("-" * 100)
        for msg in messages:
            dt = msg.date
            if dt is not None and dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            local_dt = dt.astimezone(self.tz) if dt is not None else None

            text = msg.message or "[без текста]"
            text = text.replace("\n", " ")

            self.logger.info(f"ID: {msg.id}, Дата: {local_dt.strftime('%Y-%m-%d %H:%M:%S') if local_dt else 'unknown'}, Текст: {text[:200]}")

    async def delete_messages(self, chat: str | int, messages: list[Message]) -> int:
        deleted_count = 0

        for msg in messages:
            try:
                await self.client.delete_messages(chat, msg.id)
                deleted_count += 1
            except Exception as e:
                self.logger.error(f"Не удалось удалить сообщение {msg.id}: {e}")

        return deleted_count

    async def run(self) -> None:
        start_date = self.settings.tg_start_date
        end_date = self.settings.tg_end_date
        topic_id = self.settings.tg_topic_id
        chat = self.settings.tg_chat_id

        self.logger.info(
            f"Начинаем поиск сообщений в чате {chat} для топика {self.settings.tg_topic_id} с {self.settings.tg_start_date} по {self.settings.tg_end_date}")

        if end_date < start_date:
            raise ValueError("TG_END_DATE не может быть раньше TG_START_DATE")

        messages = await self.collect_messages_for_date_range_in_topic(
            chat=chat,
            topic_id=topic_id,
            start_date=start_date,
            end_date=end_date,
        )

        await self.print_messages(messages)

        if not messages:
            return

        if self.settings.tg_dry_run:
            print("DRY-RUN включён: удаление не выполняется.")
            return

        confirm = input("Удалить эти сообщения? [y/N]: ").strip().lower()
        if confirm != "y":
            self.logger.info("Удаление отменено.")
            return

        deleted = await self.delete_messages(chat, messages)
        self.logger.info(f"Удалено сообщений: {deleted}")

async def main():

    async with TelegramTopicMessageDeleter() as deleter:
        await deleter.run()

if __name__ == "__main__":
    asyncio.run(main())
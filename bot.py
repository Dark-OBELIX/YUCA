"""Bot Discord : deux salons, ajout et scan."""

import asyncio

import discord

from barcode_reader import read_barcode
from config import Settings
from database import ProductRepository
from models import Product
from ocr import extract_text, parse_nutrition
from off_client import OpenFoodFactsClient
from scoring import compute_score

CONFIRM_EMOJI = "✅"
CANCEL_EMOJI = "❌"
CONFIRM_TIMEOUT_SECONDS = 120.0


class YucaBot(discord.Client):
    def __init__(
        self,
        settings: Settings,
        repository: ProductRepository,
        off_client: OpenFoodFactsClient,
    ) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self._settings = settings
        self._repository = repository
        self._off_client = off_client

    async def on_ready(self) -> None:
        print(f"Connecté en tant que {self.user}")

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or not message.attachments:
            return
        if message.channel.id == self._settings.add_channel_id:
            await self._handle_add(message)
        elif message.channel.id == self._settings.scan_channel_id:
            await self._handle_scan(message)

    async def _handle_scan(self, message: discord.Message) -> None:
        image_bytes = await message.attachments[0].read()
        barcode = read_barcode(image_bytes)
        if barcode is None:
            await message.reply("Je ne trouve pas de code-barres sur cette photo.")
            return

        product = self._repository.get(barcode)
        if product is None:
            product = await self._off_client.fetch_product(barcode)
            if product is None:
                await message.reply(f"Produit {barcode} inconnu. Ajoute-le dans le salon d'ajout.")
                return

        await message.reply(_format_score(product))

    async def _handle_add(self, message: discord.Message) -> None:
        if len(message.attachments) < 2:
            await message.reply("Envoie deux photos : le code-barres, puis le tableau nutritionnel.")
            return

        barcode_bytes = await message.attachments[0].read()
        table_bytes = await message.attachments[1].read()

        barcode = read_barcode(barcode_bytes)
        if barcode is None:
            await message.reply("Code-barres illisible sur la première photo.")
            return

        if self._repository.get(barcode) is not None:
            await message.reply(f"Le produit {barcode} est déjà en base.")
            return

        nutrition = parse_nutrition(extract_text(table_bytes))
        product = Product(barcode=barcode, name="", nutrition=nutrition, source="ocr")

        preview = await message.reply(
            f"Valeurs lues pour `{barcode}` :\n{_format_nutrition(product)}\n"
            f"Nom du produit ? Réponds dans ce salon, puis valide avec {CONFIRM_EMOJI}."
        )
        await preview.add_reaction(CONFIRM_EMOJI)
        await preview.add_reaction(CANCEL_EMOJI)

        try:
            name_reply = await self.wait_for(
                "message",
                check=lambda m: m.author == message.author and m.channel == message.channel,
                timeout=CONFIRM_TIMEOUT_SECONDS,
            )
            product.name = name_reply.content.strip() or "Sans nom"
            reaction, _ = await self.wait_for(
                "reaction_add",
                check=lambda r, u: r.message.id == preview.id and u == message.author,
                timeout=CONFIRM_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            await message.reply("Délai dépassé, rien n'a été enregistré.")
            return

        if str(reaction.emoji) == CONFIRM_EMOJI:
            self._repository.save(product)
            await message.reply(f"Produit {product.name} enregistré.")
        else:
            await message.reply("Ajout annulé.")


def _format_nutrition(product: Product) -> str:
    fields = {
        "Énergie (kcal)": product.nutrition.energy_kcal,
        "Sucres (g)": product.nutrition.sugars_g,
        "Graisses saturées (g)": product.nutrition.saturated_fat_g,
        "Sel (g)": product.nutrition.salt_g,
        "Fibres (g)": product.nutrition.fibers_g,
        "Protéines (g)": product.nutrition.proteins_g,
    }
    return "\n".join(
        f"- {label} : {value if value is not None else 'non lu'}"
        for label, value in fields.items()
    )


def _format_score(product: Product) -> str:
    breakdown = compute_score(product)
    lines = [
        f"**{product.name}** : **{breakdown.total}/100**",
        f"Nutrition : {breakdown.nutrition:.0f} · Additifs : {breakdown.additives:.0f} · Bio : {breakdown.organic:.0f}",
    ]
    if breakdown.capped:
        lines.append("Plafonné à 49 : additif à risque élevé présent.")
    return "\n".join(lines)

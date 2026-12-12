import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from janzeer.rpc import AsyncJanzeerRpc

# Bot token from environment
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    print("BOT_TOKEN environment variable not set")
    exit(1)

# Node URL
NODE_URL = "https://onion.janzeer.org"
rpc = AsyncJanzeerRpc(NODE_URL)

bot = Bot(token=TOKEN)
dp = Dispatcher()

@dp.message(Command("block"))
async def cmd_block(message: types.Message):
    try:
        tip = await rpc.get_tip()
        await message.answer(f"Tip: {tip}")
    except Exception as e:
        await message.answer(f"Node not reachable: {e}")

@dp.message(Command("balance"))
async def cmd_balance(message: types.Message):
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Usage: /balance <address>")
        return
    addr = args[1]
    try:
        balance = await rpc.get_balance(addr)
        await message.answer(f"Balance: {balance} JNZ")
    except Exception as e:
        await message.answer(f"Node not reachable or address invalid: {e}")

@dp.message(Command("tx"))
async def cmd_tx(message: types.Message):
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Usage: /tx <hash>")
        return
    tx_hash = args[1].lstrip("0x")
    try:
        tx = await rpc.get_transaction_by_hash(tx_hash)
        await message.answer(f"Transaction: {tx}")
    except Exception as e:
        await message.answer(f"Node not reachable or hash invalid: {e}")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())

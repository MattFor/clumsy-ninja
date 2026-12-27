import base64
import hashlib
import itertools
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "bin" / "clumsy-ninja-patch"
loader = SourceFileLoader("clumsy_ninja_patch", str(TOOL))
spec = spec_from_loader(loader.name, loader)
assert spec
patch = module_from_spec(spec)
loader.exec_module(patch)

HAS_CODE, LARGE_HEAP = 0x0101000C, 0x0101035A


def axml(ids, attrs):
	"""A binary manifest with a resource map and one element; attrs are (name index, type, data)."""
	res_map = struct.pack(f"<HHI{len(ids)}I", 0x0180, 8, 8 + 4 * len(ids), *ids)
	body = b"".join(struct.pack("<IIiHBBI", 0, name, -1, 8, 0, kind, data) for name, kind, data in attrs)
	ext = struct.pack("<IIHHHHHH", 0xFFFFFFFF, 0, 20, 20, len(attrs), 0, 0, 0)
	element = struct.pack("<HHIII", 0x0102, 16, 16 + len(ext) + len(body), 1, 0xFFFFFFFF) + ext + body
	chunks = res_map + element
	return struct.pack("<HHI", 0x0003, 8, 8 + len(chunks)) + chunks


class Manifest(unittest.TestCase):
	def test_allow_backup_becomes_debuggable(self):
		ids = [HAS_CODE, patch.ATTR_ALLOW_BACKUP, LARGE_HEAP]
		src = axml(ids, [(0, 0x12, 0xFFFFFFFF), (1, 0x12, 0), (2, 0x12, 0xFFFFFFFF)])
		out = patch.patch_manifest(src)
		self.assertEqual(len(out), len(src))
		self.assertEqual(struct.unpack_from("<3I", out, 16), (HAS_CODE, patch.ATTR_DEBUGGABLE, LARGE_HEAP))
		value = 8 + 20 + 16 + 20 + 20 + 12  # typed value of the second attribute
		self.assertEqual(struct.unpack_from("<HBBI", out, value), (8, 0, 0x12, 0xFFFFFFFF))

	def test_refuses_a_manifest_without_allow_backup(self):
		with self.assertRaises(SystemExit):
			patch.patch_manifest(axml([HAS_CODE, LARGE_HEAP], [(0, 0x12, 0xFFFFFFFF)]))

	def test_refuses_a_debuggable_manifest(self):
		ids = [HAS_CODE, patch.ATTR_DEBUGGABLE, patch.ATTR_ALLOW_BACKUP]
		with self.assertRaises(SystemExit):
			patch.patch_manifest(axml(ids, [(2, 0x12, 0)]))

	def test_adds_config_changes_to_the_game_only(self):
		ids = [HAS_CODE, 0x0101001F]
		movie = axml(ids, [(1, 0x11, 0x480)])
		out = patch.patch_config_changes(movie + axml(ids, [(1, 0x11, 0x4A0)]))
		self.assertEqual(out, movie + axml(ids, [(1, 0x11, 0x6F0)]))
		with self.assertRaises(SystemExit):
			patch.patch_config_changes(movie)


def string_pool(*strings):
	data, offsets = b"", []
	for text in strings:
		offsets.append(len(data))
		data += struct.pack("<H", len(text)) + text.encode("utf-16-le") + b"\0\0"
	data += bytes(-len(data) % 4)
	start = 28 + 4 * len(strings)
	return (
		struct.pack(f"<HHIIIIII{len(offsets)}I", 1, 28, start + len(data), len(strings), 0, 0, start, 0, *offsets)
		+ data
	)


def elements(axml):
	"""The elements of a binary manifest: (name, {resource id: string or typed value}), or (/name, {}) for an end."""
	size, count, _, _, start = struct.unpack_from("<IIIII", axml, 12)
	strings, found = [], []
	for offset in struct.unpack_from(f"<{count}I", axml, 36):
		at = 8 + start + offset
		length = struct.unpack_from("<H", axml, at)[0]
		strings.append(axml[at + 2 : at + 2 + 2 * length].decode("utf-16-le"))
	at = 8 + size
	ids = struct.unpack_from(f"<{struct.unpack_from('<I', axml, at + 4)[0] // 4 - 2}I", axml, at + 8)
	while at < len(axml):
		kind, header, size = struct.unpack_from("<HHI", axml, at)
		if kind == 0x0102:
			attributes = {}
			for i in range(struct.unpack_from("<H", axml, at + header + 12)[0]):
				_, name, raw, _, _, kind, value = struct.unpack_from("<IIIHBBI", axml, at + header + 20 + 20 * i)
				assert raw == (value if kind == 3 else 0xFFFFFFFF)
				attributes[ids[name], strings[name]] = strings[value] if kind == 3 else (kind, value)
			found.append((strings[struct.unpack_from("<I", axml, at + header + 4)[0]], attributes))
		elif kind == 0x0103:
			found.append(("/" + strings[struct.unpack_from("<I", axml, at + header + 4)[0]], {}))
		at += size
	assert at == len(axml)
	return found


def node(kind, name, *attributes):
	"""The start (0x0102) or end (0x0103) of an element; attributes are (name index, raw value, type, data)."""
	body = b"".join(struct.pack("<IIIHBBI", 0, i, raw, 8, 0, t, v) for i, raw, t, v in attributes)
	ext = struct.pack("<HHHHHH", 20, 20, len(attributes), 0, 0, 0) + body if kind == 0x0102 else b""
	return struct.pack("<HHIIiiI", kind, 16, 24 + len(ext), 1, -1, -1, name) + ext


class SaveKit(unittest.TestCase):
	def manifest(self):
		pool = string_pool("name", "application", "activity", "the.game")
		res_map = struct.pack("<HHII", 0x0180, 8, 12, 0x01010003)
		game = node(0x0102, 2, (0, 3, 3, 3)) + node(0x0103, 2)
		chunks = pool + res_map + node(0x0102, 1) + game + node(0x0103, 1)
		return struct.pack("<HHI", 3, 8, 8 + len(chunks)) + chunks

	def test_parts_go_to_the_end_of_the_application(self):
		before, out = elements(self.manifest()), patch.add_save_kit(self.manifest())
		self.assertEqual(struct.unpack_from("<I", out, 4)[0], len(out))
		after = elements(out)
		self.assertEqual(after[:3] + after[-1:], before)
		parts = [(tag, dict(attributes)) for tag, attributes in patch.SAVE_KIT]
		self.assertEqual(after[3:-1:2], parts)
		self.assertEqual(after[4:-1:2], [("/" + tag, {}) for tag, _ in parts])

	def test_attributes_are_in_the_order_of_their_ids(self):
		for _, attributes in patch.SAVE_KIT:
			ids = [res_id for (res_id, _), _ in attributes]
			self.assertEqual(ids, sorted(ids))

	def test_dex_holds_the_classes_the_manifest_names(self):
		dex = zlib.decompress(base64.b64decode(patch.SAVE_KIT_DEX))
		self.assertEqual(struct.unpack_from("<I", dex, 32)[0], len(dex))
		for tag, attributes in patch.SAVE_KIT:
			if tag != "meta-data":
				self.assertIn(("L" + str(dict(attributes)[patch.NAME]).replace(".", "/") + ";").encode(), dex)


class Storage(unittest.TestCase):
	def manifest(self, *storage):
		"""A manifest with INTERNET and largeHeap; storage names two more permissions and two more flags."""
		names = ["name", *storage[2:], "largeHeap", "uses-permission", "application", "INTERNET", *storage[:2]]
		pool = string_pool(*names)
		res_map = struct.pack("<HHI4I", 0x0180, 8, 24, 0x01010003, 0x01010603, 0x01010614, LARGE_HEAP)
		asked = b"".join(node(0x0102, 4, (0, i, 3, i)) + node(0x0103, 4) for i in (6, 7, 8))
		flags = [(i, 0xFFFFFFFF, 0x12, 0xFFFFFFFF) for i in (1, 2, 3)]
		chunks = pool + res_map + asked + node(0x0102, 5, *flags) + node(0x0103, 5)
		return struct.pack("<HHI", 3, 8, 8 + len(chunks)) + chunks

	def test_only_the_storage_parts_leave_the_manifest(self):
		out = patch.remove_storage_access(self.manifest(*sorted(patch.STORAGE_ACCESS)))
		self.assertEqual(struct.unpack_from("<I", out, 4)[0], len(out))
		expected = [
			("uses-permission", {(0x01010003, "name"): "INTERNET"}),
			("/uses-permission", {}),
			("application", {(LARGE_HEAP, "largeHeap"): (0x12, 0xFFFFFFFF)}),
			("/application", {}),
		]
		self.assertEqual(elements(out), expected)

	def test_refuses_a_manifest_without_the_storage_parts(self):
		with self.assertRaises(SystemExit):
			patch.remove_storage_access(self.manifest("CAMERA", "VIBRATE", "one", "two"))


class DrawnMovements(unittest.TestCase):
	def test_hooks_lead_into_the_new_code(self):
		code = zlib.decompress(base64.b64decode(patch.DRAWN_CODE))
		end = patch.DRAWN_PLACE + len(code)
		self.assertLess(end, 0x947128)  # QuestManager::StartNewTerm
		for at, old, new in patch.DRAWN_HOOKS:
			self.assertEqual(len(old), len(new))
			distance = struct.unpack("<I", new)[0] & 0x3FFFFFF
			target = at + 4 * (distance - (distance >> 25 << 26))
			self.assertTrue(patch.DRAWN_PLACE <= target < end)

	@unittest.skipUnless(shutil.which("clang"), "needs clang")
	def test_objects_are_shown_between_their_last_two_places(self):
		with tempfile.TemporaryDirectory() as folder:
			source = Path(__file__).with_name("smooth_test.c")
			subprocess.run(["clang", "-Wall", "-Werror", "-o", f"{folder}/test", source, "-lm"], check=True)
			subprocess.run([f"{folder}/test"], check=True)


class Notifications(unittest.TestCase):
	def test_twin_follows_its_element(self):
		pool = string_pool("name", "manifest", "uses-permission", "INTERNET", "WAKE_LOCK")
		asked = b"".join(node(0x0102, 2, (0, i, 3, i)) + node(0x0103, 2) for i in (3, 4))
		chunks = pool + struct.pack("<HHII", 0x0180, 8, 12, 0x01010003) + node(0x0102, 1) + asked + node(0x0103, 1)
		out = patch.add_twin(struct.pack("<HHI", 3, 8, 8 + len(chunks)) + chunks, "INTERNET", "POST_NOTIFICATIONS")
		self.assertEqual(struct.unpack_from("<I", out, 4)[0], len(out))
		names = [value for tag, attributes in elements(out) for value in attributes.values()]
		self.assertEqual(names, ["INTERNET", "POST_NOTIFICATIONS", "WAKE_LOCK"])
		tags = [tag for tag, _ in elements(out)]
		self.assertEqual(tags, ["manifest", *["uses-permission", "/uses-permission"] * 3, "/manifest"])
		with self.assertRaises(SystemExit):
			patch.add_twin(out, "CAMERA", "POST_NOTIFICATIONS")

	def test_dex_holds_the_classes_that_replace_the_game_s(self):
		dex = zlib.decompress(base64.b64decode(patch.NOTIFICATION_DEX))
		self.assertEqual(struct.unpack_from("<I", dex, 32)[0], len(dex))
		for name in ("NmgNotification", "NmgNotificationReceiver"):
			self.assertIn(f"Lorg/naturalmotion/NmgSystem/{name};".encode(), dex)
		# the library registers these; a missing one ends the game at its start
		for name in ("onNativeInit", "LocalNotificationCallback", "PushNotificationCallback", "SetDeviceTokenCallback"):
			self.assertIn(name.encode() + b"\0", dex)
		self.assertIn(b"shouldShowRequestPermissionRationale\0", dex)
		# PHOTO_ENTRY calls this
		self.assertIn(b"RemoveLocalNotificationFromScheduledList\0", dex)

	def test_a_release_updates_the_copy_before_it(self):
		old, new = (struct.unpack("<HBBI", code)[3] for code in patch.VERSION_CODE)
		self.assertEqual(old, 13300053)
		self.assertGreater(new, old)
		mov, movk = struct.unpack("<II", patch.VERSION_READ[2])
		self.assertEqual((mov >> 5 & 0xFFFF) | (movk >> 5 & 0xFFFF) << 16, old)
		halves = struct.unpack("<HHHH", patch.VERSION_READ_32[2])
		low, high = (
			(a & 0xF) << 12 | (a >> 10 & 1) << 11 | (b >> 12 & 7) << 8 | b & 0xFF
			for a, b in zip(halves[::2], halves[1::2], strict=True)
		)
		self.assertEqual(low | high << 16, old)


class Cutout(unittest.TestCase):
	def test_application_class_is_replaced_in_place(self):
		old, new = (name.encode("utf-16-le") for name in patch.APP_CLASS)
		out = patch.patch_app_class(b"head" + old + b"tail")
		self.assertEqual(out, b"head" + new + b"tail")
		self.assertEqual(len(old), len(new))

	def test_refuses_a_manifest_with_another_application_class(self):
		with self.assertRaises(SystemExit):
			patch.patch_app_class("some.other.Application".encode("utf-16-le"))

	def test_dex_holds_the_class_the_manifest_names(self):
		dex = base64.b64decode("".join(patch.CUTOUT_DEX))
		self.assertEqual(dex[:4], b"dex\n")
		self.assertEqual(struct.unpack_from("<I", dex, 32)[0], len(dex))  # file size in the header
		self.assertIn(("L" + patch.APP_CLASS[1].replace(".", "/") + ";").encode(), dex)
		self.assertIn(b"layoutInDisplayCutoutMode", dex)
		self.assertIn(patch.DATA_INSIDE.removeprefix("assets/").encode(), dex)


class PatcherApp(unittest.TestCase):
	def test_parts_are_the_classes_of_the_tool(self):
		script = TOOL.parent.parent / "patcher/clumsy-ninja/own.sh"
		with tempfile.TemporaryDirectory() as tmp:
			subprocess.run([script, tmp], check=True)
			parts = {path.name: path.read_bytes() for path in Path(tmp).iterdir()}
		self.assertEqual(sorted(parts), ["classes.dex", "classes2.dex", "classes3.dex"])
		self.assertEqual(parts["classes2.dex"], base64.b64decode("".join(patch.CUTOUT_DEX)))


class Library(unittest.TestCase):
	def test_refuses_an_unknown_library(self):
		with self.assertRaises(SystemExit):
			patch.patch_lib(b"\0" * 64, 60)

	def test_refuses_unexpected_bytes(self):
		with self.assertRaises(SystemExit):
			patch.patch_bytes(bytearray(8), 0, b"\x02\0\0\0", b"\x01\0\0\0")

	CODE = (
		"DRAG",
		"STORE",
		"RESUME_HOOK",
		"RESUME_CAVE",
		"LOADING_HOOK",
		"LOADING_CAVE",
		"WAKE_HOOK",
		"WAKE_CAVE",
		"DRAIN",
		"SCREEN_ON",
		"STORAGE",
		"VERSION_READ",
		"NO_ADVERTS",
		"NO_RATING",
		"REPLAY_START",
		"REPLAY_CAVE",
		"SEARCH_FIRST",
		"SEARCH_OBB",
		"SEARCH_APK",
		"NAME_HOOK",
		"NAME_CAVE",
		"TYPED_HOOK",
		"TYPED_CAVE",
		"EDITION_LINK",
		"EDITION_TEXT",
		"EDITION_SIZE",
		"EDITION_READ",
		"EDITION_HOOK",
		"EDITION_CAVE",
	)

	def patches(self):
		return [getattr(patch, name) for name in self.CODE] + list(patch.REPLAY_HOOKS)

	def test_replay_hooks_call_the_start_of_a_function(self):
		start, _, cave = patch.REPLAY_CAVE
		for offset, _, new in patch.REPLAY_HOOKS:
			(call,) = struct.unpack("<I", new)
			self.assertEqual(call >> 26, 0b100101)
			at = offset + ((call & 0x3FFFFFF) - ((call & 0x2000000) << 1)) * 4 - start
			self.assertIn(at, range(len(cave)))
			self.assertTrue(at == 0 or cave[at - 4 : at] == bytes.fromhex("c0035fd6"))  # after the `ret` of another

	def test_a_changed_dex_has_the_right_checksums(self):
		offset, old, new = patch.PHOTO_ENTRY
		self.assertEqual(len(old), len(new))
		dex = patch.patch_dex(bytes(offset) + old + bytes(8))
		self.assertEqual(dex[offset:], new + bytes(8))
		self.assertEqual(dex[12:32], hashlib.sha1(dex[32:]).digest())
		self.assertEqual(struct.unpack_from("<I", dex, 8)[0], zlib.adler32(dex[12:]))

	def test_a_photo_has_the_name_of_its_format(self):
		_, old, new = patch.PHOTO
		self.assertEqual((len(new), new[:-4], new[-4:]), (len(old), old[:-4], b".jpg"))

	def test_settings_page_shows_the_version_of_the_tool(self):
		offset, _, text = patch.EDITION_TEXT
		self.assertEqual(text.rstrip(b"\0"), patch.EDITION)
		self.assertIn(f"\nMattFor Edition v{patch.VERSION}".encode(), patch.EDITION)
		self.assertRegex(patch.VERSION, r"^\d+\.\d+\.\d+$")
		# mov w21, #size and adr x10, text
		self.assertEqual(struct.unpack("<I", patch.EDITION_SIZE[2])[0], 0x52800015 | len(patch.EDITION) << 5)
		at, _, adr = patch.EDITION_READ
		adr = struct.unpack("<I", adr)[0]
		distance = (adr >> 5 & 0x7FFFF) << 2 | adr >> 29 & 3
		self.assertEqual((adr & 0x9F00001F, at + distance - (1 << 21)), (0x1000000A, offset))

	def test_version_is_not_older_than_the_changelog(self):
		changelog = (TOOL.parent.parent / "CHANGELOG.md").read_text(encoding="utf-8")
		released = re.search(r"^## \[(\d+)\.(\d+)\.(\d+)\]", changelog, re.MULTILINE)
		assert released
		self.assertGreaterEqual([int(n) for n in patch.VERSION.split(".")], [int(n) for n in released.groups()])

	def test_code_patches_replace_whole_instructions(self):
		for offset, old, new in self.patches():
			self.assertEqual(len(old), len(new))
			self.assertEqual(len(old) % 4, 0)
			self.assertEqual(offset % 4, 0)

	def test_code_patches_do_not_overlap(self):
		spans = sorted((offset, offset + len(old)) for offset, old, _ in self.patches())
		for (_, end), (start, _) in itertools.pairwise(spans):
			self.assertLessEqual(end, start)

	def test_replaces_expected_bytes(self):
		data = bytearray(b"\x02\0\0\0rest")
		patch.patch_bytes(data, 0, b"\x02\0\0\0", b"\x01\0\0\0")
		self.assertEqual(bytes(data), b"\x01\0\0\0rest")


def branches(code):
	"""Every jump of a script as (position, target); fails when a jump or a function ends inside an instruction."""
	found, starts, ends, at = [], set(), set(), 0
	while at < len(code):
		starts.add(at)
		after = at + (1 if code[at] < 0x80 else 3 + struct.unpack_from("<H", code, at + 1)[0])
		if code[at] in (patch.JUMP, patch.IF):
			found.append((at, after + struct.unpack_from("<h", code, after - 2)[0]))
		elif code[at] in (patch.FUNCTION, patch.FUNCTION2):
			ends.add(after + struct.unpack_from("<H", code, after - 2)[0])
		at = after
	assert at == len(code) and {target for _, target in found} | ends <= starts | {at}
	return found


def jump(length):
	return struct.pack("<BHh", patch.JUMP, 2, length)


class Screens(unittest.TestCase):
	STOP = b"\x07"

	def test_edits_are_whole_scripts_in_order(self):
		for *_, edits in patch.SCREENS:
			for start, end, new in edits:
				self.assertLessEqual(start, end)
				branches(new)
			for (_, end, _), (start, _, _) in itertools.pairwise(edits):
				self.assertLessEqual(end, start)

	def test_push_keeps_the_type_of_a_value(self):
		self.assertEqual(patch.push("a", 1, True, False), b"\x96\x0c\0" + b"\0a\0" + b"\7\1\0\0\0" + b"\5\1" + b"\5\0")

	def run_script(self, code, scope):
		"""Run the few instructions that the arithmetic of the screens uses."""
		stack, at = [], 0
		while at < len(code):
			op, size = code[at : at + 1], 1 if code[at] < 0x80 else 3 + struct.unpack_from("<H", code, at + 1)[0]
			body, at = code[at + 3 : at + size], at + size
			if op == b"\x96":
				while body:
					if body[0] == 0:
						text, body = body[1:].split(b"\0", 1)
						stack.append(text.decode())
					else:
						stack.append(struct.unpack_from("<i", body, 1)[0])
						body = body[5:]
			elif op[0] == patch.IF:
				at += struct.unpack("<h", body)[0] if stack.pop() else 0
			elif op == patch.GET:
				stack.append(scope[stack.pop()])
			elif op == patch.NOT:
				stack.append(not stack.pop())
			elif op == patch.POP:
				stack.pop()
			elif op == patch.TIMER:
				stack.append(scope["now"])
			elif op == patch.CALL:
				self.assertEqual((name := stack.pop(), stack.pop()), (name, 0))
				stack.append(scope[name]())
			elif op == patch.CALL_METHOD:
				name, owner = stack.pop(), stack.pop()
				stack.append(owner[name](*[stack.pop() for _ in range(stack.pop())]))
			elif op in (patch.SET, patch.LOCAL):
				value = stack.pop()
				scope[stack.pop()] = value
			elif op == patch.MEMBER:
				name, owner = stack.pop(), stack.pop()
				stack.append(len(owner) if name == "length" else owner.get(name))
			elif op == patch.SET_MEMBER:
				value, name = stack.pop(), stack.pop()
				stack.pop()[name] = value
			else:
				right, left = stack.pop(), stack.pop()
				stack.append({patch.SUBTRACT: left - right, patch.MULTIPLY: left * right}.get(op, left / (right or 1)))
		self.assertEqual(stack, [])

	def test_path_returns_to_the_belt_of_a_replay_once(self):
		sized = []
		scope = {"ResizeStage": lambda: sized.append(1), "_root": {}, "menuData": {"belts": [{}] * 99}}
		scope["currentPosition"] = 91  # level 9 of 99, counted from the top
		self.run_script(patch.PATH_POSITION, scope)
		self.assertEqual((scope["currentPosition"], sized), (91, [1]))
		scope["_root"]["replayLevel"] = 1
		self.run_script(patch.PATH_POSITION, scope)
		self.assertEqual((scope["currentPosition"], scope["_root"]["replayLevel"]), (99, 0))

	def test_rewind_takes_the_same_time_at_each_frame_rate(self):
		code = patch.push("cf") + patch.read("cf") + patch.REWIND_STEP + patch.SET
		for rate in (30, 60, 120):
			scope = {"cf": 90, "now": 0}
			for frame in range(1, 2 * rate + 1):
				scope |= {"rewindTime": scope["now"], "now": round(frame * 1000 / rate)}
				self.run_script(code, scope)
			self.assertAlmostEqual(scope["cf"], 30)

	def test_loading_texts_fit_the_width(self):
		for width, height in ((640, 960), (1080, 1920), (1440, 3120), (1536, 2048)):
			texts = {"mc_hint": {}, "btn_policy": {}}
			scale = height * 100 / 1024
			scope = {"Stage": {"width": width}, "bg": {"_yscale": scale}, "Math": {"min": min}}
			self.run_script(patch.LOADING_TEXTS, scope | {"mc_main": {"mc_content": texts}})
			for text in texts.values():
				self.assertEqual(text["_xscale"], text["_yscale"])
				self.assertLessEqual(text["_xscale"], 100)
				self.assertLess(578 * scale / 100 * text["_xscale"] / 100, width * 0.9)

	def test_info_parts_are_whole_tags_with_new_ids(self):
		camera = bytearray(0x7000)
		for start, size, _ in patch.INFO_TAGS:
			struct.pack_into("<HI", camera, start, 2 << 6 | 63, size - 6)
		tags, at, codes = patch.info_tags(bytes(camera)), 0, []
		while at < len(tags):
			code, size = struct.unpack_from("<HI", tags, at)
			codes.append(code >> 6)
			at += 6 + size
		self.assertEqual((at, codes), (len(tags), [2, 2, 2, 2, 71, 71, 37, 39, 56]))
		self.assertEqual([struct.unpack_from("<H", tags, 6)[0], struct.unpack_from("<H", tags, 78)[0]], [300, 301])

	def test_text_table_gets_one_text_in_each_language(self):
		def pack(*texts):
			return b"".join(struct.pack("<I", len(text.encode())) + text.encode() + b"\0" for text in texts)

		names = [*patch.INFO_TEXTS, "KOREAN"]
		head = struct.pack("<I", 6) + pack(*names)
		old = pack("TXT_OK", *"abcdef")
		texts = [*patch.INFO_TEXTS.values(), patch.INFO_TEXTS["US ENGLISH"]]
		out = patch.add_text(head + struct.pack("<I", 1) + old)
		self.assertEqual(out, head + struct.pack("<I", 2) + old + pack("TXT_BELT_REPLAY_INFO", *texts))
		with self.assertRaises(SystemExit):
			patch.add_text(struct.pack("<I", 1) + pack("KOREAN") + struct.pack("<I", 0))

	def test_splice_corrects_jumps_and_function_sizes(self):
		# a function with a loop: jump over the old code to the end, old code, jump back to the start
		loop = jump(3 + 5) + self.STOP * 3 + jump(-13)
		code = self.STOP + patch.function(loop) + self.STOP
		at = code.index(self.STOP * 3)
		for new in (patch.push("longer", 1), b"", self.STOP):
			out = patch.splice(code, at, at + 3, new)
			self.assertEqual(
				out, self.STOP + patch.function(jump(len(new) + 5) + new + jump(-10 - len(new))) + self.STOP
			)
			branches(out)

	def test_splice_leaves_other_code_alone(self):
		before = patch.function(jump(1) + self.STOP) + self.STOP
		after = patch.unless(patch.read("name"), self.STOP)
		self.assertEqual(patch.splice(before + after, len(before), len(before), self.STOP), before + self.STOP + after)

	def test_screen_sizes_follow_the_new_script(self):
		def screen(script):
			tag = struct.pack("<HI", 12 << 6 | 63, len(script)) + script
			size = struct.pack("<I", 8 + len(tag) + 2)
			return size, b"GFX\x08" + size + tag + b"\0\0"

		size, movie = screen(self.STOP * 2)
		gfx = b"\0$Nmg\0\0\0\0Z\0F" + size + zlib.compress(movie)
		edits = ((14, 15, b""), (15, 16, patch.push("text")))
		out = patch.patch_screen(gfx, hashlib.sha256(gfx).hexdigest(), 8, edits)
		size, movie = screen(patch.push("text"))
		self.assertEqual(out[:16], gfx[:12] + size)
		self.assertEqual(zlib.decompress(out[16:]), movie)
		more = zlib.decompress(patch.patch_screen(gfx, hashlib.sha256(gfx).hexdigest(), 8, edits, b"new tag")[16:])
		self.assertEqual(more, movie[:4] + struct.pack("<I", len(more)) + b"new tag" + movie[8:])
		with self.assertRaises(SystemExit):
			patch.patch_screen(gfx, "0" * 64, 8, edits)


if __name__ == "__main__":
	unittest.main()

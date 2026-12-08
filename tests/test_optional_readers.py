"""Real integration with the optional libraries. Skipped where they are not installed (pip install ".[pdf,phone]")."""
import importlib.util
import io
import unittest

from helpers import WorkspaceCase

from rolekeel import documents, storage

HAS_PDF = importlib.util.find_spec("pypdf") is not None
HAS_PHONE = importlib.util.find_spec("phonenumbers") is not None


def pdf_bytes(*pages):
    """A small real PDF, one line of text per page (an empty string gives a page without text)."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", "", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for text in pages:
        stream = f"BT /F1 10 Tf 40 700 Td ({text}) Tj ET" if text else ""
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {len(objects)} 0 R "
                       "/Resources << /Font << /F1 3 0 R >> >> >>")
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    table = f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    return out + (table + f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF\n").encode()


class Base(WorkspaceCase):
    DEMO = False
    LINE = "Education and experience of the applicant. "

    def setUp(self):
        super().setUp()
        self.ws.add_vacancy("v1", {"company": "Acme", "title": "Analyst", "country": "DE", "description": "English."})

    def file(self, data, name="cv.pdf"):
        path = self.ws.documents / "v1" / name
        path.write_bytes(data)
        return path

    def check(self):
        profile = self.ws.profile()
        profile["contact"] = {"email": "jonas@example.com", "phone": "+49 170 1234567"}
        return documents.check(self.ws, "v1", profile)


@unittest.skipUnless(HAS_PDF, "pypdf not installed")
class RealPdf(Base):
    def test_text_is_read_and_checked(self):
        self.file(pdf_bytes(self.LINE + "jonas@example.com"))
        self.assertEqual(self.check(), {"problems": [], "warnings": [], "unchecked": []})
        self.file(pdf_bytes(self.LINE + "other@elsewhere.example"))
        self.assertIn("does not match", " ".join(self.check()["problems"]))

    def test_a_page_without_text_is_reported_and_a_scan_is_not_passed(self):
        self.file(pdf_bytes(self.LINE, ""))
        self.assertIn("page(s) 2", " ".join(self.check()["unchecked"]))
        self.file(pdf_bytes("", ""))
        self.assertIn("a scan?", " ".join(self.check()["unchecked"]))

    def encrypted(self, user, owner):
        import pypdf
        writer = pypdf.PdfWriter(clone_from=io.BytesIO(pdf_bytes(self.LINE)))
        writer.encrypt(user_password=user, owner_password=owner, algorithm="RC4-128")
        data = io.BytesIO()
        writer.write(data)
        return data.getvalue()

    def test_a_file_that_only_restricts_editing_is_read(self):
        self.file(self.encrypted("", "owner"))
        self.assertEqual(self.check()["problems"], [])

    def test_password_protected_and_damaged_files_stop_approval(self):
        self.file(self.encrypted("secret", "owner"))
        self.assertIn("password-protected", " ".join(self.check()["problems"]))
        self.file(b"%PDF-1.4 and then nothing sensible")
        self.assertTrue(self.check()["problems"])


@unittest.skipUnless(HAS_PHONE, "phonenumbers not installed")
class RealPhoneNumbers(Base):
    def test_national_formats_are_compared(self):
        storage.write_text(self.ws.documents / "v1" / "cv.md", "Phone: 0170 1234567\nStudied 2019 - 2023, grade 1,7\n")
        self.assertEqual(self.check()["problems"], [])
        storage.write_text(self.ws.documents / "v1" / "cv.md", "Phone: 030 23125123\n")
        self.assertIn("phone number", " ".join(self.check()["problems"]))


if __name__ == "__main__":
    unittest.main()

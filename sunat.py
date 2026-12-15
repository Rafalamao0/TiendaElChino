"""XML UBL, firma digital y servicios web de SUNAT (SEE del Contribuyente)."""
import base64, binascii, datetime as dt, hashlib, io, zipfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from xml.sax.saxutils import escape

import requests
from lxml import etree
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12

URLS = {
    "beta": "https://e-beta.sunat.gob.pe/ol-ti-itcpfegem-beta/billService",
    "produccion": "https://e-factura.sunat.gob.pe/ol-ti-itcpfegem/billService",
}
NS = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "ds": "http://www.w3.org/2000/09/xmldsig#",
    "ext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
    "sac": "urn:sunat:names:specification:ubl:peru:schema:xsd:SunatAggregateComponents-1",
}
INVOICE = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
SUMMARY = "urn:sunat:names:specification:ubl:peru:schema:xsd:SummaryDocuments-1"
DS = NS["ds"]


def dinero(x):
    return Decimal(str(x)).quantize(Decimal("0.01"), ROUND_HALF_UP)


def totales(items):
    """Calcula base, IGV y total; los registros históricos incluyen IGV."""
    lineas = []
    for it in items:
        importe = dinero(Decimal(str(it["cantidad"])) * Decimal(str(it["precio"])))
        if it.get("precio_igv_incluido", True):
            total = importe
            base = dinero(total / Decimal("1.18"))
            igv = total - base
        else:
            base = importe
            igv = dinero(base * Decimal("0.18"))
            total = base + igv
        lineas.append({**it, "total": total, "base": base, "igv": igv})
    return (lineas, sum(l["base"] for l in lineas), sum(l["igv"] for l in lineas),
            sum(l["total"] for l in lineas))


def en_letras(monto):
    u = ("CERO UNO DOS TRES CUATRO CINCO SEIS SIETE OCHO NUEVE DIEZ ONCE DOCE TRECE CATORCE "
         "QUINCE DIECISEIS DIECISIETE DIECIOCHO DIECINUEVE VEINTE VEINTIUNO VEINTIDOS VEINTITRES "
         "VEINTICUATRO VEINTICINCO VEINTISEIS VEINTISIETE VEINTIOCHO VEINTINUEVE").split()
    d = {3: "TREINTA", 4: "CUARENTA", 5: "CINCUENTA", 6: "SESENTA", 7: "SETENTA", 8: "OCHENTA", 9: "NOVENTA"}
    c = ["", "CIENTO", "DOSCIENTOS", "TRESCIENTOS", "CUATROCIENTOS", "QUINIENTOS",
         "SEISCIENTOS", "SETECIENTOS", "OCHOCIENTOS", "NOVECIENTOS"]

    def n(x):
        if x < 30:
            return u[x]
        if x < 100:
            return d[x // 10] + (" Y " + u[x % 10] if x % 10 else "")
        if x == 100:
            return "CIEN"
        if x < 1000:
            return c[x // 100] + (" " + n(x % 100) if x % 100 else "")
        miles = "MIL" if x // 1000 == 1 else n(x // 1000).replace("VEINTIUNO", "VEINTIUN") + " MIL"
        return miles + (" " + n(x % 1000) if x % 1000 else "")

    entero = int(monto)
    return f"SON {n(entero)} CON {int((monto - entero) * 100):02d}/100 SOLES"


def el(padre, tag, texto=None, **attr):
    pref, nombre = tag.split(":")
    e = etree.SubElement(padre, f"{{{NS[pref]}}}{nombre}", {k: str(v) for k, v in attr.items()})
    if texto is not None:
        e.text = str(texto)
    return e


def raiz(ns, nombre):
    r = etree.Element(f"{{{ns}}}{nombre}", nsmap={None: ns, **NS})
    hueco = el(el(el(r, "ext:UBLExtensions"), "ext:UBLExtension"), "ext:ExtensionContent")
    return r, hueco


def firma_ref(r, cfg):
    s = el(r, "cac:Signature")
    el(s, "cbc:ID", "SignSUNAT")
    p = el(s, "cac:SignatoryParty")
    el(el(p, "cac:PartyIdentification"), "cbc:ID", cfg["ruc"])
    el(el(p, "cac:PartyName"), "cbc:Name", cfg["razon_social"])
    el(el(el(s, "cac:DigitalSignatureAttachment"), "cac:ExternalReference"), "cbc:URI", "#SignSUNAT")


def impuesto(padre, base, igv, con_categoria=None):
    t = el(padre, "cac:TaxTotal")
    el(t, "cbc:TaxAmount", igv, currencyID="PEN")
    s = el(t, "cac:TaxSubtotal")
    if base is not None:
        el(s, "cbc:TaxableAmount", base, currencyID="PEN")
    el(s, "cbc:TaxAmount", igv, currencyID="PEN")
    cat = el(s, "cac:TaxCategory")
    if con_categoria:
        el(cat, "cbc:Percent", "18.00")
        el(cat, "cbc:TaxExemptionReasonCode", "10")
    sc = el(cat, "cac:TaxScheme")
    el(sc, "cbc:ID", "1000")
    el(sc, "cbc:Name", "IGV")
    el(sc, "cbc:TaxTypeCode", "VAT")


def xml_boleta(cfg, b):
    lineas, base, igv, total = totales(b["items"])
    unidad_codigo = {"unitario": "NIU", "kilogramo": "KGM", "paquete": "PK"}
    r, hueco = raiz(INVOICE, "Invoice")
    el(r, "cbc:UBLVersionID", "2.1")
    el(r, "cbc:CustomizationID", "2.0")
    el(r, "cbc:ID", f"{b['serie']}-{b['numero']}")
    el(r, "cbc:IssueDate", b["fecha"])
    el(r, "cbc:IssueTime", b["hora"])
    el(r, "cbc:InvoiceTypeCode", "03", listID="0101")
    el(r, "cbc:Note", en_letras(total), languageLocaleID="1000")
    el(r, "cbc:DocumentCurrencyCode", "PEN")
    firma_ref(r, cfg)

    emisor = el(el(r, "cac:AccountingSupplierParty"), "cac:Party")
    el(el(emisor, "cac:PartyIdentification"), "cbc:ID", cfg["ruc"], schemeID="6")
    legal = el(emisor, "cac:PartyLegalEntity")
    el(legal, "cbc:RegistrationName", cfg["razon_social"])
    el(el(legal, "cac:RegistrationAddress"), "cbc:AddressTypeCode", "0000")

    cli = el(el(r, "cac:AccountingCustomerParty"), "cac:Party")
    el(el(cli, "cac:PartyIdentification"), "cbc:ID", b["dni"] or "-", schemeID="1" if b["dni"] else "0")
    el(el(cli, "cac:PartyLegalEntity"), "cbc:RegistrationName", b["cliente"] or "CLIENTES VARIOS")

    pago = el(r, "cac:PaymentTerms")
    el(pago, "cbc:ID", "FormaPago")
    el(pago, "cbc:PaymentMeansID", "Contado")
    impuesto(r, base, igv, con_categoria=True)
    m = el(r, "cac:LegalMonetaryTotal")
    el(m, "cbc:LineExtensionAmount", base, currencyID="PEN")
    el(m, "cbc:TaxInclusiveAmount", total, currencyID="PEN")
    el(m, "cbc:PayableAmount", total, currencyID="PEN")

    for i, l in enumerate(lineas, 1):
        cant = Decimal(str(l["cantidad"]))
        codigo_unidad = unidad_codigo.get(l.get("unidad", "unitario"), "NIU")
        x = el(r, "cac:InvoiceLine")
        el(x, "cbc:ID", i)
        el(x, "cbc:InvoicedQuantity", cant, unitCode=codigo_unidad)
        el(x, "cbc:LineExtensionAmount", l["base"], currencyID="PEN")
        ref = el(el(x, "cac:PricingReference"), "cac:AlternativeConditionPrice")
        el(ref, "cbc:PriceAmount", (l["total"] / cant).quantize(Decimal("0.01"), ROUND_HALF_UP), currencyID="PEN")
        el(ref, "cbc:PriceTypeCode", "01")
        impuesto(x, l["base"], l["igv"], con_categoria=True)
        el(el(x, "cac:Item"), "cbc:Description", l["nombre"])
        el(el(x, "cac:Price"), "cbc:PriceAmount",
           (l["base"] / cant).quantize(Decimal("0.0000000001")), currencyID="PEN")
    return r, hueco


def xml_resumen(cfg, ident, fecha_boletas, hoy, boletas):
    r, hueco = raiz(SUMMARY, "SummaryDocuments")
    el(r, "cbc:UBLVersionID", "2.0")
    el(r, "cbc:CustomizationID", "1.1")
    el(r, "cbc:ID", ident)
    el(r, "cbc:ReferenceDate", fecha_boletas)
    el(r, "cbc:IssueDate", hoy)
    firma_ref(r, cfg)
    sup = el(r, "cac:AccountingSupplierParty")
    el(sup, "cbc:CustomerAssignedAccountID", cfg["ruc"])
    el(sup, "cbc:AdditionalAccountID", "6")
    el(el(el(sup, "cac:Party"), "cac:PartyLegalEntity"), "cbc:RegistrationName", cfg["razon_social"])
    for i, b in enumerate(boletas, 1):
        _, _, igv, total = totales(b["items"])
        x = el(r, "sac:SummaryDocumentsLine")
        el(x, "cbc:LineID", i)
        el(x, "cbc:DocumentTypeCode", "03")
        el(x, "cbc:ID", f"{b['serie']}-{b['numero']}")
        if b["dni"]:
            c = el(x, "cac:AccountingCustomerParty")
            el(c, "cbc:CustomerAssignedAccountID", b["dni"])
            el(c, "cbc:AdditionalAccountID", "1")
        el(el(x, "cac:Status"), "cbc:ConditionCode", "1")
        el(x, "sac:TotalAmount", total, currencyID="PEN")
        p = el(x, "sac:BillingPayment")
        el(p, "cbc:PaidAmount", total, currencyID="PEN")
        el(p, "cbc:InstructionID", "01")
        impuesto(x, None, igv, con_categoria=True)
    return r, hueco


def cargar_certificado(cfg, carpeta: Path):
    """Usa tu .pfx. En modo beta, si no hay, crea uno de prueba."""
    if cfg.get("certificado"):
        datos = (carpeta / cfg["certificado"]).read_bytes()
        key, cert, _ = pkcs12.load_key_and_certificates(datos, cfg["clave_certificado"].encode())
        return key, cert
    if cfg["modo"] != "beta":
        raise ValueError("En producción debes indicar tu certificado digital (.pfx).")
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nombre = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "PRUEBA " + cfg["ruc"])])
    ahora = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(ahora).not_valid_after(ahora + dt.timedelta(days=365))
            .sign(key, hashes.SHA256()))
    return key, cert


def _c14n(nodo):
    return etree.tostring(nodo, method="c14n")


def firmar(r, hueco, key, cert):
    """Firma XMLDSig 'enveloped' dentro de ext:ExtensionContent."""
    digest = base64.b64encode(hashlib.sha256(_c14n(r)).digest()).decode()
    sig = etree.SubElement(hueco, f"{{{DS}}}Signature", Id="SignSUNAT")
    def d(p, tag, texto=None, **a):
        e = etree.SubElement(p, f"{{{DS}}}{tag}", a)
        e.text = texto
        return e
    si = d(sig, "SignedInfo")
    d(si, "CanonicalizationMethod", Algorithm="http://www.w3.org/TR/2001/REC-xml-c14n-20010315")
    d(si, "SignatureMethod", Algorithm="http://www.w3.org/2001/04/xmldsig-more#rsa-sha256")
    ref = d(si, "Reference", URI="")
    d(d(ref, "Transforms"), "Transform", Algorithm="http://www.w3.org/2000/09/xmldsig#enveloped-signature")
    d(ref, "DigestMethod", Algorithm="http://www.w3.org/2001/04/xmlenc#sha256")
    d(ref, "DigestValue", digest)
    valor = key.sign(_c14n(si), padding.PKCS1v15(), hashes.SHA256())
    d(sig, "SignatureValue", base64.b64encode(valor).decode())
    der = cert.public_bytes(serialization.Encoding.DER)
    d(d(d(sig, "KeyInfo"), "X509Data"), "X509Certificate", base64.b64encode(der).decode())
    return etree.tostring(r, xml_declaration=True, encoding="UTF-8")


def comprimir(nombre, xml):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(nombre + ".xml", xml)
    return buf.getvalue()


class SunatError(Exception):
    pass


def _texto_por_nombre(nodo, nombre):
    for elem in nodo.iter():
        if etree.QName(elem).localname == nombre:
            return elem.text.strip() if elem.text else ""
    return ""


def _soap(cfg, cuerpo):
    usuario = cfg["ruc"] + cfg["usuario_sol"]
    sobre = f"""<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:ser="http://service.sunat.gob.pe" xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
<soapenv:Header><wsse:Security><wsse:UsernameToken><wsse:Username>{escape(usuario)}</wsse:Username><wsse:Password>{escape(cfg['clave_sol'])}</wsse:Password></wsse:UsernameToken></wsse:Security></soapenv:Header>
<soapenv:Body>{cuerpo}</soapenv:Body></soapenv:Envelope>"""
    try:
        resp = requests.post(URLS[cfg["modo"]], data=sobre.encode(), timeout=60,
                             headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": ""})
        doc = etree.fromstring(resp.content, etree.XMLParser(resolve_entities=False, no_network=True))
    except (requests.RequestException, etree.XMLSyntaxError) as e:
        raise SunatError(f"No se pudo comunicar con SUNAT: {e}")
    falla = doc.find(".//{*}Fault")
    if falla is not None:
        codigo = _texto_por_nombre(falla, "faultcode")
        detalle = _texto_por_nombre(falla, "faultstring")
        raise SunatError(f"SUNAT: {codigo} {detalle}".strip())
    return doc


def enviar_resumen(cfg, nombre, contenido_zip):
    doc = _soap(cfg, f"<ser:sendSummary><fileName>{nombre}.zip</fileName>"
                     f"<contentFile>{base64.b64encode(contenido_zip).decode()}</contentFile></ser:sendSummary>")
    ticket = _texto_por_nombre(doc, "ticket")
    if not ticket:
        raise SunatError("SUNAT no devolvió un ticket.")
    return ticket


def consultar_ticket(cfg, ticket):
    """Devuelve (estado, mensaje, cdr_zip). estado: aceptada | rechazada | enviada."""
    doc = _soap(cfg, f"<ser:getStatus><ticket>{escape(ticket)}</ticket></ser:getStatus>")
    codigo = (_texto_por_nombre(doc, "statusCode")).lstrip("0") or "0"
    contenido = _texto_por_nombre(doc, "content")
    if codigo == "98":
        return "enviada", "SUNAT sigue procesando. Consulta en unos segundos.", None
    if not contenido:
        return "enviada", f"Sin constancia todavía (código {codigo}).", None
    try:
        cdr = base64.b64decode(contenido, validate=True)
        with zipfile.ZipFile(io.BytesIO(cdr)) as z:
            nombre = next(n for n in z.namelist() if n.lower().endswith(".xml"))
            x = etree.fromstring(z.read(nombre), etree.XMLParser(resolve_entities=False, no_network=True))
    except (binascii.Error, zipfile.BadZipFile, StopIteration, etree.XMLSyntaxError) as e:
        raise SunatError(f"SUNAT devolvió una constancia inválida: {e}")
    rc = x.findtext(".//{*}ResponseCode")
    desc = x.findtext(".//{*}Description") or ""
    return ("aceptada" if rc == "0" else "rechazada"), f"{rc}: {desc}", cdr

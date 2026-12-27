//! JSON -> Rust value ("value codec", decoder half).
//!
//! rasn's own JER decoder (rasn 0.30.0, src/jer/de.rs, MIT OR Apache-2.0) with the changes
//! listed in enc.rs, so that every value of the corpus can be handed to rasn's UPER encoder.
use std::fmt::Display;

use serde_json::{Map, Value};

use rasn::{
    de::Error,
    error::DecodeError,
    types::{
        Any, BitString, BmpString, Constraints, Constructed, Date, DecodeChoice, Enumerated,
        GeneralString, GeneralizedTime, GraphicString, Ia5String, IntegerType, NumericString, ObjectIdentifier,
        Oid, PrintableString, RealType, SequenceOf, SetOf, Tag, TeletexString, UtcTime, Utf8String, VisibleString,
    },
    Codec, Decode,
};

/// The value is refused by one of rasn's types (or by the generated type).
fn err(msg: impl Display) -> DecodeError {
    DecodeError::custom(msg, Codec::Jer)
}

/// The JSON text does not have the form the generated type asks for: an adapter problem
/// or bindings whose structure differs from the ASN.1 type; rasn_oracle.py reports it as
/// a skip.
fn shape(msg: impl Display) -> DecodeError {
    DecodeError::custom(format!("JSON shape: {msg}"), Codec::Jer)
}

fn mismatch(needed: &str, found: &Value) -> DecodeError {
    let mut f = found.to_string();
    if f.len() > 80 {
        f.truncate(80);
        f.push_str("...");
    }
    shape(format!("expected {needed}, found {f}"))
}

pub struct Decoder {
    // `None` = component absent from the JSON object.
    stack: Vec<Option<Value>>,
    // members of the enclosing objects that are not (yet) claimed by a component: this is
    // where the components of extension addition groups are found (X.697 flattens groups).
    leftovers: Vec<Map<String, Value>>,
}

impl Decoder {
    pub fn new(root: Value) -> Self {
        Self { stack: vec![Some(root)], leftovers: vec![] }
    }

    fn pop(&mut self) -> Result<Value, DecodeError> {
        self.stack.pop().flatten().ok_or_else(|| err("value missing"))
    }

    fn string(&mut self) -> Result<String, DecodeError> {
        match self.pop()? {
            Value::String(s) => Ok(s),
            v => Err(mismatch("string", &v)),
        }
    }

    fn latin1(&mut self) -> Result<Vec<u8>, DecodeError> {
        self.string()?
            .chars()
            .map(|c| u8::try_from(c as u32).map_err(|_| err(format!("character U+{:04X} does not fit one octet", c as u32))))
            .collect()
    }

    fn hex(&mut self) -> Result<Vec<u8>, DecodeError> {
        let s = self.string()?;
        if s.len() % 2 != 0 || !s.is_ascii() {
            return Err(shape("invalid hex string"));
        }
        (0..s.len() / 2)
            .map(|i| u8::from_str_radix(&s[2 * i..2 * i + 2], 16).map_err(|_| shape("invalid hex string")))
            .collect()
    }

    fn fields<const RC: usize, const EC: usize, D: Constructed<RC, EC>>() -> Vec<&'static str> {
        let mut names = D::FIELDS.iter().map(|f| f.name).collect::<Vec<&str>>();
        if let Some(extended_fields) = D::EXTENDED_FIELDS {
            names.extend(extended_fields.iter().map(|f| f.name));
        }
        names
    }

    fn object(&mut self) -> Result<Map<String, Value>, DecodeError> {
        match self.pop()? {
            Value::Object(m) => Ok(m),
            v => Err(mismatch("object", &v)),
        }
    }
}

impl rasn::Decoder for Decoder {
    type Ok = ();
    type Error = DecodeError;
    type AnyDecoder<const R: usize, const E: usize> = Self;

    fn decode_any(&mut self, _tag: Tag) -> Result<Any, DecodeError> {
        self.hex().map(Any::new)
    }

    fn decode_bit_string(&mut self, _t: Tag, _c: &Constraints) -> Result<BitString, DecodeError> {
        let s = self.string()?;
        let mut bits = BitString::with_capacity(s.len());
        for c in s.chars() {
            match c {
                '0' => bits.push(false),
                '1' => bits.push(true),
                _ => return Err(shape("bit string is not made of 0 and 1")),
            }
        }
        Ok(bits)
    }

    fn decode_bool(&mut self, _t: Tag) -> Result<bool, DecodeError> {
        match self.pop()? {
            Value::Bool(b) => Ok(b),
            v => Err(mismatch("boolean", &v)),
        }
    }

    fn decode_enumerated<E: Enumerated>(&mut self, _t: Tag) -> Result<E, DecodeError> {
        let identifier = self.string()?;
        E::from_identifier(&identifier).ok_or_else(|| err(format!("no enumeration item named {identifier}")))
    }

    fn decode_integer<I: IntegerType>(&mut self, _t: Tag, _c: &Constraints) -> Result<I, DecodeError> {
        let value = self.pop()?;
        let small: Option<i128> = match &value {
            Value::Number(n) => n.as_i64().map(i128::from).or_else(|| n.as_u64().map(i128::from)),
            Value::String(s) => s.parse::<i128>().ok(),
            _ => None,
        };
        if let Some(v) = small {
            return v.try_into().map_err(|_| DecodeError::integer_overflow(I::WIDTH, Codec::Jer));
        }
        match &value {
            Value::String(s) => {
                let big = s.parse::<num_bigint::BigInt>().map_err(|_| mismatch("integer", &value))?;
                I::try_from_signed_bytes(&big.to_signed_bytes_be(), Codec::Jer)
            }
            _ => Err(mismatch("integer", &value)),
        }
    }

    fn decode_real<R: RealType>(&mut self, _t: Tag, _c: &Constraints) -> Result<R, DecodeError> {
        let s = self.string()?;
        let bits = s
            .strip_prefix("f64:")
            .and_then(|h| u64::from_str_radix(h, 16).ok())
            .ok_or_else(|| shape("expected f64:<hex>"))?;
        R::try_from_float(f64::from_bits(bits)).ok_or_else(|| err("REAL value does not fit the Rust type"))
    }

    fn decode_null(&mut self, _t: Tag) -> Result<(), DecodeError> {
        match self.pop()? {
            Value::Null => Ok(()),
            v => Err(mismatch("null", &v)),
        }
    }

    fn decode_object_identifier(&mut self, _t: Tag) -> Result<ObjectIdentifier, DecodeError> {
        let s = self.string()?;
        let arcs = s
            .split('.')
            .map(|arc| arc.parse::<u32>().map_err(|_| err(format!("OID arc {arc} does not fit u32"))))
            .collect::<Result<Vec<u32>, _>>()?;
        Oid::new(&arcs).map(ObjectIdentifier::from).ok_or_else(|| err(format!("rasn rejects the OID {s}")))
    }

    fn decode_sequence<const RC: usize, const EC: usize, D, DF, F>(
        &mut self,
        _: Tag,
        _: Option<DF>,
        decode_fn: F,
    ) -> Result<D, DecodeError>
    where
        D: Constructed<RC, EC>,
        F: FnOnce(&mut Self) -> Result<D, DecodeError>,
    {
        let mut value_map = self.object()?;
        let mut field_names = Self::fields::<RC, EC, D>();
        field_names.reverse();
        let depth = self.stack.len();
        for name in field_names {
            self.stack.push(value_map.remove(name));
        }
        self.leftovers.push(value_map);
        let result = (decode_fn)(self);
        let rest = self.leftovers.pop();
        let result = result?;
        self.stack.truncate(depth);
        if let Some(name) = rest.and_then(|m| m.keys().next().cloned()) {
            return Err(shape(format!("component {name} is not known to the generated type")));
        }
        Ok(result)
    }

    fn decode_sequence_of<D: Decode>(&mut self, _t: Tag, _c: &Constraints) -> Result<SequenceOf<D>, DecodeError> {
        match self.pop()? {
            Value::Array(items) => items
                .into_iter()
                .map(|v| {
                    self.stack.push(Some(v));
                    D::decode(self)
                })
                .collect(),
            v => Err(mismatch("array", &v)),
        }
    }

    fn decode_set_of<D: Decode + Eq + core::hash::Hash>(
        &mut self,
        _t: Tag,
        _c: &Constraints,
    ) -> Result<SetOf<D>, DecodeError> {
        match self.pop()? {
            Value::Array(items) => items.into_iter().try_fold(SetOf::new(), |mut acc, v| {
                self.stack.push(Some(v));
                acc.insert(D::decode(self)?);
                Ok(acc)
            }),
            v => Err(mismatch("array", &v)),
        }
    }

    fn decode_octet_string<'b, T: From<Vec<u8>> + From<&'b [u8]>>(
        &'b mut self,
        _: Tag,
        _c: &Constraints,
    ) -> Result<T, DecodeError> {
        self.hex().map(T::from)
    }

    fn decode_utf8_string(&mut self, _t: Tag, _c: &Constraints) -> Result<Utf8String, DecodeError> {
        self.string()
    }

    fn decode_visible_string(&mut self, _t: Tag, _c: &Constraints) -> Result<VisibleString, DecodeError> {
        self.string()?.try_into().map_err(|e| err(format!("VisibleString: {e:?}")))
    }

    fn decode_general_string(&mut self, _t: Tag, _c: &Constraints) -> Result<GeneralString, DecodeError> {
        GeneralString::from_bytes(&self.latin1()?).map_err(|e| err(format!("GeneralString: {e:?}")))
    }

    fn decode_graphic_string(&mut self, _t: Tag, _c: &Constraints) -> Result<GraphicString, DecodeError> {
        GraphicString::from_bytes(&self.latin1()?).map_err(|e| err(format!("GraphicString: {e:?}")))
    }

    fn decode_ia5_string(&mut self, _t: Tag, _c: &Constraints) -> Result<Ia5String, DecodeError> {
        self.string()?.try_into().map_err(|e| err(format!("IA5String: {e:?}")))
    }

    fn decode_printable_string(&mut self, _t: Tag, _c: &Constraints) -> Result<PrintableString, DecodeError> {
        self.string()?.try_into().map_err(|e| err(format!("PrintableString: {e:?}")))
    }

    fn decode_numeric_string(&mut self, _t: Tag, _c: &Constraints) -> Result<NumericString, DecodeError> {
        self.string()?.try_into().map_err(|e| err(format!("NumericString: {e:?}")))
    }

    fn decode_teletex_string(&mut self, _t: Tag, _c: &Constraints) -> Result<TeletexString, DecodeError> {
        TeletexString::from_bytes(&self.latin1()?).map_err(|e| err(format!("TeletexString: {e:?}")))
    }

    fn decode_bmp_string(&mut self, _t: Tag, _c: &Constraints) -> Result<BmpString, DecodeError> {
        // BmpString is built from UTF-16BE octets (TryFrom<String> also takes the octets
        // of the string as UTF-16BE, which is not what JER means).
        let mut octets = vec![];
        for c in self.string()?.chars() {
            let unit = u16::try_from(c as u32)
                .map_err(|_| err(format!("BMPString: character U+{:04X} is outside the BMP", c as u32)))?;
            octets.extend_from_slice(&unit.to_be_bytes());
        }
        BmpString::try_from(octets).map_err(|e| err(format!("BMPString: {e:?}")))
    }

    fn decode_optional_with_explicit_prefix<D: Decode>(&mut self, _: Tag) -> Result<Option<D>, DecodeError> {
        self.decode_optional()
    }

    fn decode_explicit_prefix<D: Decode>(&mut self, _t: Tag) -> Result<D, DecodeError> {
        D::decode(self)
    }

    fn decode_utc_time(&mut self, _t: Tag) -> Result<UtcTime, DecodeError> {
        rasn::ber::de::Decoder::parse_any_utc_time_string(self.string()?)
    }

    fn decode_generalized_time(&mut self, _t: Tag) -> Result<GeneralizedTime, DecodeError> {
        rasn::ber::de::Decoder::parse_any_generalized_time_string(self.string()?)
    }

    fn decode_date(&mut self, _t: Tag) -> Result<Date, DecodeError> {
        rasn::ber::de::Decoder::parse_date_string(&self.string()?)
    }

    fn decode_set<const RC: usize, const EC: usize, FIELDS, SET, D, F>(
        &mut self,
        _t: Tag,
        decode_fn: D,
        field_fn: F,
    ) -> Result<SET, DecodeError>
    where
        SET: Decode + Constructed<RC, EC>,
        FIELDS: Decode,
        D: Fn(&mut Self::AnyDecoder<RC, EC>, usize, Tag) -> Result<FIELDS, DecodeError>,
        F: FnOnce(Vec<FIELDS>) -> Result<SET, DecodeError>,
    {
        let mut value_map = self.object()?;
        let mut fields = vec![];
        // only the components that are present: the generated code treats the others as
        // absent (OPTIONAL / DEFAULT) or reports them as missing.
        let mut present = vec![];
        for (index, field) in SET::FIELDS.iter().enumerate() {
            if let Some(v) = value_map.remove(field.name) {
                present.push((index, field.tag, v));
            }
        }
        for (index, field) in SET::EXTENDED_FIELDS.iter().flat_map(|fields| fields.iter()).enumerate() {
            if let Some(v) = value_map.remove(field.name) {
                present.push((index + SET::FIELDS.len(), field.tag, v));
            }
        }
        if let Some(name) = value_map.keys().next() {
            return Err(shape(format!("component {name} is not known to the generated type")));
        }
        for (index, tag, v) in present {
            self.stack.push(Some(v));
            fields.push((decode_fn)(self, index, tag)?);
        }
        (field_fn)(fields)
    }

    fn decode_choice<D>(&mut self, _c: &Constraints) -> Result<D, DecodeError>
    where
        D: DecodeChoice,
    {
        let map = self.object()?;
        if map.len() != 1 {
            return Err(shape("a CHOICE value is an object with one member"));
        }
        let (name, value) = map.into_iter().next().unwrap();
        let index = D::IDENTIFIERS
            .iter()
            .position(|id| *id == name)
            .ok_or_else(|| shape(format!("no alternative named {name}")))?;
        // IDENTIFIERS and VARIANTS + EXTENDED_VARIANTS are both in declaration order.  An
        // alternative that is itself an untagged CHOICE has several tags: any of them
        // selects it, the nested decode_choice then goes by name again.
        let all = [D::VARIANTS, D::EXTENDED_VARIANTS.unwrap_or(&[])].concat();
        let tag = all.get(index).ok_or_else(|| shape(format!("no tag for alternative {name}")))?.smallest_tag();
        self.stack.push(Some(value));
        D::from_tag(self, tag)
    }

    fn decode_optional<D: Decode>(&mut self) -> Result<Option<D>, DecodeError> {
        match self.stack.pop() {
            None => Err(err("value missing")),
            Some(None) => Ok(None),
            Some(Some(v)) => {
                self.stack.push(Some(v));
                Some(D::decode(self)).transpose()
            }
        }
    }

    fn decode_optional_with_tag<D: Decode>(&mut self, _: Tag) -> Result<Option<D>, DecodeError> {
        self.decode_optional()
    }

    fn decode_optional_with_constraints<D: Decode>(&mut self, _: &Constraints) -> Result<Option<D>, DecodeError> {
        self.decode_optional()
    }

    fn decode_optional_with_tag_and_constraints<D: Decode>(
        &mut self,
        _t: Tag,
        _c: &Constraints,
    ) -> Result<Option<D>, DecodeError> {
        self.decode_optional()
    }

    fn decode_extension_addition_with_explicit_tag_and_constraints<D>(
        &mut self,
        tag: Tag,
        constraints: &Constraints,
    ) -> Result<Option<D>, DecodeError>
    where
        D: Decode,
    {
        self.decode_extension_addition_with_tag_and_constraints::<D>(tag, constraints)
    }

    fn decode_extension_addition_with_tag_and_constraints<D>(
        &mut self,
        _: Tag,
        _: &Constraints,
    ) -> Result<Option<D>, DecodeError>
    where
        D: Decode,
    {
        self.decode_optional()
    }

    fn decode_extension_addition_group<const RC: usize, const EC: usize, D: Decode + Constructed<RC, EC>>(
        &mut self,
    ) -> Result<Option<D>, DecodeError> {
        // the slot of the group itself (never present in the JSON object)
        match self.stack.pop() {
            None => return Err(err("value missing")),
            Some(Some(v)) => {
                self.stack.push(Some(v));
                return Some(D::decode(self)).transpose();
            }
            Some(None) => {}
        }
        let mut group = Map::new();
        if let Some(parent) = self.leftovers.last_mut() {
            for name in Self::fields::<RC, EC, D>() {
                if let Some(v) = parent.remove(name) {
                    group.insert(name.to_string(), v);
                }
            }
        }
        if group.is_empty() {
            return Ok(None);
        }
        self.stack.push(Some(Value::Object(group)));
        Some(D::decode(self)).transpose()
    }

    fn codec(&self) -> Codec {
        Codec::Jer
    }
}

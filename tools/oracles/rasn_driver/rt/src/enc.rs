//! Rust value -> JSON ("value codec", encoder half).
//!
//! This is rasn's own JER encoder (rasn 0.30.0, src/jer/enc.rs, MIT OR Apache-2.0) with the
//! lossy or unimplemented parts replaced, so that every value rasn's UPER decoder can
//! return can also be printed:
//!
//!   INTEGER        JSON number when it fits i64/u64, otherwise a decimal string
//!   REAL           "f64:<16 hex digits>" (the IEEE 754 bits; no decimal conversion)
//!   BIT STRING     a string of '0' and '1'
//!   BMPString      a JSON string (JER prints the UTF-16BE octets as if they were UTF-8)
//!   Teletex/General/GraphicString   a JSON string, one character per octet (ISO 8859-1)
//!   extension addition groups       flattened into the enclosing object (X.697)
//!   DEFAULT components              always printed, also when equal to the default value,
//!                                   so that the default rasn-compiler generated is visible
//!
//! Everything else is as in JER.
use std::fmt::Display;

use serde_json::{Map, Value};

use rasn::{
    error::EncodeError,
    types::{self, Constraints, Identifier, IntegerType, RealType, Tag},
    Codec,
};

type ValueMap = Map<String, Value>;

fn err(msg: impl Display) -> EncodeError {
    <EncodeError as rasn::enc::Error>::custom(msg, Codec::Jer)
}

fn latin1(bytes: &[u8]) -> Value {
    Value::String(bytes.iter().map(|&b| b as char).collect())
}

fn hex(bytes: &[u8]) -> Value {
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        s.push_str(&format!("{:02X}", b));
    }
    Value::String(s)
}

pub struct Encoder {
    stack: Vec<&'static str>,
    constructed_stack: Vec<ValueMap>,
    root_value: Option<Value>,
    // tag of the alternative selected by the last CHOICE encoded with this encoder
    choice_tag: Option<Tag>,
}

impl Default for Encoder {
    fn default() -> Self {
        Self::new()
    }
}

impl Encoder {
    pub fn new() -> Self {
        Self { stack: vec![], constructed_stack: vec![], root_value: None, choice_tag: None }
    }

    pub fn to_json(self) -> Result<Value, EncodeError> {
        self.root_value.ok_or_else(|| err("no root value"))
    }

    fn put(&mut self, value: Value) -> Result<(), EncodeError> {
        match self.stack.pop() {
            Some(id) => {
                self.constructed_stack
                    .last_mut()
                    .ok_or_else(|| err("internal stack mismatch"))?
                    .insert(id.to_string(), value);
            }
            None => {
                self.root_value = Some(value);
            }
        };
        Ok(())
    }
}

impl rasn::Encoder<'_> for Encoder {
    type Ok = ();
    type Error = EncodeError;
    type AnyEncoder<'this, const R: usize, const E: usize> = Encoder;

    fn encode_any(&mut self, _t: Tag, value: &types::Any, _: Identifier) -> Result<(), EncodeError> {
        self.put(hex(value.as_bytes()))
    }

    fn encode_bool(&mut self, _: Tag, value: bool, _: Identifier) -> Result<(), EncodeError> {
        self.put(Value::Bool(value))
    }

    fn encode_bit_string(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &types::BitStr,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        let s: String = value.iter().map(|b| if *b { '1' } else { '0' }).collect();
        self.put(Value::String(s))
    }

    fn encode_enumerated<E: types::Enumerated>(
        &mut self,
        _: Tag,
        value: &E,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        self.put(Value::String(String::from(value.identifier())))
    }

    fn encode_object_identifier(&mut self, _t: Tag, value: &[u32], _: Identifier) -> Result<(), EncodeError> {
        self.put(Value::String(
            value.iter().map(|arc| format!("{arc}")).collect::<Vec<String>>().join("."),
        ))
    }

    fn encode_integer<I: IntegerType>(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &I,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        if let Some(as_i64) = value.to_i64() {
            self.put(Value::Number(as_i64.into()))
        } else if let Some(as_u64) = value.to_u64() {
            self.put(Value::Number(as_u64.into()))
        } else {
            let big = value.to_bigint().ok_or_else(|| err("integer cannot be converted to BigInt"))?;
            self.put(Value::String(big.to_string()))
        }
    }

    fn encode_real<R: RealType>(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &R,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        let (bytes, len) = value.to_ieee754_bytes();
        let bytes = &bytes.as_ref()[..len];
        match len {
            8 => {
                let mut s = String::from("f64:");
                for b in bytes {
                    s.push_str(&format!("{:02X}", b));
                }
                self.put(Value::String(s))
            }
            4 => {
                let mut a = [0u8; 4];
                a.copy_from_slice(bytes);
                let v = f32::from_be_bytes(a) as f64;
                self.put(Value::String(format!("f64:{:016X}", v.to_bits())))
            }
            _ => Err(err("REAL value is neither f32 nor f64")),
        }
    }

    fn encode_null(&mut self, _: Tag, _: Identifier) -> Result<(), EncodeError> {
        self.put(Value::Null)
    }

    fn encode_octet_string(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &[u8],
        _: Identifier,
    ) -> Result<(), EncodeError> {
        self.put(hex(value))
    }

    fn encode_general_string(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &types::GeneralString,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        self.put(latin1(value.as_bytes()))
    }

    fn encode_graphic_string(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &types::GraphicString,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        self.put(latin1(value.as_bytes()))
    }

    fn encode_utf8_string(&mut self, _t: Tag, _c: &Constraints, value: &str, _: Identifier) -> Result<(), EncodeError> {
        self.put(Value::String(value.into()))
    }

    fn encode_visible_string(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &types::VisibleString,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        self.put(latin1(value.as_iso646_bytes()))
    }

    fn encode_ia5_string(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &types::Ia5String,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        self.put(latin1(value.as_iso646_bytes()))
    }

    fn encode_printable_string(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &types::PrintableString,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        self.put(latin1(value.as_bytes()))
    }

    fn encode_numeric_string(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &types::NumericString,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        self.put(latin1(value.as_bytes()))
    }

    fn encode_teletex_string(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &types::TeletexString,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        self.put(latin1(&value.to_bytes()))
    }

    fn encode_bmp_string(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &types::BmpString,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        let mut s = String::new();
        for pair in value.to_bytes().chunks(2) {
            let unit = u32::from(pair[0]) << 8 | u32::from(pair[1]);
            s.push(char::from_u32(unit).ok_or_else(|| err(format!("BMPString holds the surrogate {unit:04X}")))?);
        }
        self.put(Value::String(s))
    }

    fn encode_generalized_time(
        &mut self,
        _t: Tag,
        value: &types::GeneralizedTime,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        self.put(latin1(&rasn::ber::enc::Encoder::datetime_to_canonical_generalized_time_bytes(value)))
    }

    fn encode_utc_time(&mut self, _t: Tag, value: &types::UtcTime, _: Identifier) -> Result<(), EncodeError> {
        self.put(latin1(&rasn::ber::enc::Encoder::datetime_to_canonical_utc_time_bytes(value)))
    }

    fn encode_date(&mut self, _t: Tag, value: &types::Date, _: Identifier) -> Result<(), EncodeError> {
        self.put(latin1(&rasn::ber::enc::Encoder::naivedate_to_date_bytes(value)))
    }

    fn encode_explicit_prefix<V: rasn::Encode>(&mut self, _: Tag, value: &V, _: Identifier) -> Result<(), EncodeError> {
        value.encode(self)
    }

    fn encode_sequence<'b, const RL: usize, const EL: usize, C, F>(
        &'b mut self,
        _t: Tag,
        encoder_scope: F,
        _: Identifier,
    ) -> Result<(), EncodeError>
    where
        C: types::Constructed<RL, EL>,
        F: FnOnce(&mut Self::AnyEncoder<'b, RL, EL>) -> Result<(), EncodeError>,
    {
        let mut field_names = C::FIELDS.iter().map(|f| f.name).collect::<Vec<&str>>();
        if let Some(extended_fields) = C::EXTENDED_FIELDS {
            field_names.extend(extended_fields.iter().map(|f| f.name));
        }
        field_names.reverse();
        let depth = self.stack.len();
        for name in field_names {
            self.stack.push(name);
        }
        self.constructed_stack.push(ValueMap::new());
        (encoder_scope)(self)?;
        if self.stack.len() < depth {
            return Err(err("internal stack mismatch (more components encoded than declared)"));
        }
        self.stack.truncate(depth);
        let value_map = self.constructed_stack.pop().ok_or_else(|| err("internal stack mismatch"))?;
        self.put(Value::Object(value_map))
    }

    fn encode_sequence_of<E: rasn::Encode>(
        &mut self,
        _t: Tag,
        value: &[E],
        _c: &Constraints,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        let mut items = Vec::with_capacity(value.len());
        for v in value {
            let mut item_encoder = Self::new();
            v.encode(&mut item_encoder)?;
            items.push(item_encoder.to_json()?);
        }
        self.put(Value::Array(items))
    }

    fn encode_set<'b, const RL: usize, const EL: usize, C, F>(
        &'b mut self,
        tag: Tag,
        value: F,
        _: Identifier,
    ) -> Result<(), EncodeError>
    where
        C: types::Constructed<RL, EL>,
        F: FnOnce(&mut Self::AnyEncoder<'b, RL, EL>) -> Result<(), EncodeError>,
    {
        self.encode_sequence::<RL, EL, C, F>(tag, value, Identifier::EMPTY)
    }

    fn encode_set_of<E: rasn::Encode + Eq + core::hash::Hash>(
        &mut self,
        _t: Tag,
        value: &types::SetOf<E>,
        _c: &Constraints,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        let mut items = vec![];
        for v in value.to_vec() {
            let mut item_encoder = Self::new();
            v.encode(&mut item_encoder)?;
            items.push(item_encoder.to_json()?);
        }
        self.put(Value::Array(items))
    }

    fn encode_some<E: rasn::Encode>(&mut self, value: &E, _: Identifier) -> Result<(), EncodeError> {
        value.encode(self)
    }

    fn encode_some_with_tag_and_constraints<E: rasn::Encode>(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: &E,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        value.encode(self)
    }

    fn encode_or_default<E: rasn::Encode + Default + PartialEq>(
        &mut self,
        value: &E,
        identifier: Identifier,
    ) -> Result<(), EncodeError> {
        self.encode_some(value, identifier)
    }

    fn encode_with_tag_or_default<E: rasn::Encode + Default + PartialEq>(
        &mut self,
        tag: Tag,
        value: &E,
        identifier: Identifier,
    ) -> Result<(), EncodeError> {
        self.encode_some_with_tag(tag, value, identifier)
    }

    fn encode_default<E: rasn::Encode + PartialEq>(
        &mut self,
        value: &E,
        _default: impl FnOnce() -> E,
        identifier: Identifier,
    ) -> Result<(), EncodeError> {
        self.encode_some(value, identifier)
    }

    fn encode_default_with_tag<E: rasn::Encode + PartialEq>(
        &mut self,
        tag: Tag,
        value: &E,
        _default: impl FnOnce() -> E,
        identifier: Identifier,
    ) -> Result<(), EncodeError> {
        self.encode_some_with_tag(tag, value, identifier)
    }

    fn encode_default_with_explicit_prefix<E: rasn::Encode + PartialEq>(
        &mut self,
        tag: Tag,
        value: &E,
        _default: impl FnOnce() -> E,
        identifier: Identifier,
    ) -> Result<(), EncodeError> {
        self.encode_explicit_prefix(tag, value, identifier)
    }

    fn encode_default_with_tag_and_constraints<E: rasn::Encode + PartialEq>(
        &mut self,
        tag: Tag,
        constraints: &Constraints,
        value: &E,
        _default: impl FnOnce() -> E,
        identifier: Identifier,
    ) -> Result<(), EncodeError> {
        self.encode_some_with_tag_and_constraints(tag, constraints, value, identifier)
    }

    fn encode_default_with_constraints<E: rasn::Encode + PartialEq>(
        &mut self,
        constraints: &Constraints,
        value: &E,
        _default: impl FnOnce() -> E,
        identifier: Identifier,
    ) -> Result<(), EncodeError> {
        self.encode_some_with_tag_and_constraints(E::TAG, constraints, value, identifier)
    }

    fn encode_none<E: rasn::Encode>(&mut self, _: Identifier) -> Result<(), EncodeError> {
        self.stack.pop();
        Ok(())
    }

    fn encode_none_with_tag(&mut self, _t: Tag, _: Identifier) -> Result<(), EncodeError> {
        self.stack.pop();
        Ok(())
    }

    fn encode_choice<E: rasn::Encode + types::Choice>(
        &mut self,
        _c: &Constraints,
        tag: Tag,
        encode_fn: impl FnOnce(&mut Self) -> Result<Tag, EncodeError>,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        // The alternative is encoded with a private encoder so that the name stack of the
        // enclosing SEQUENCE is left alone.
        let mut inner = Self::new();
        let inner_tag = (encode_fn)(&mut inner)?;
        // IDENTIFIERS and VARIANTS + EXTENDED_VARIANTS are both in declaration order.  An
        // alternative that is itself an untagged CHOICE is a subtree of tags, and the derive
        // macro passes Tag::EOC for it: the tag selected inside the nested CHOICE finds it.
        let all = [E::VARIANTS, E::EXTENDED_VARIANTS.unwrap_or(&[])].concat();
        let find = |t: &Tag| all.iter().position(|tree| types::TagTree::tag_contains(t, core::slice::from_ref(tree)));
        let (index, selected) = [Some(tag), Some(inner_tag), inner.choice_tag]
            .into_iter()
            .flatten()
            .find_map(|t| find(&t).map(|i| (i, t)))
            .ok_or_else(|| err(format!("alternative with tag {tag:?} not found in the CHOICE")))?;
        self.choice_tag = Some(selected);
        let identifier = E::IDENTIFIERS.get(index).ok_or_else(|| err("CHOICE alternative without identifier"))?;
        let mut value_map = ValueMap::new();
        value_map.insert(identifier.to_string(), inner.to_json()?);
        self.put(Value::Object(value_map))
    }

    fn encode_extension_addition<E: rasn::Encode>(
        &mut self,
        _t: Tag,
        _c: &Constraints,
        value: E,
        _: Identifier,
    ) -> Result<(), EncodeError> {
        value.encode(self)
    }

    fn encode_extension_addition_group<const RL: usize, const EL: usize, E>(
        &mut self,
        value: Option<&E>,
        _: Identifier,
    ) -> Result<(), EncodeError>
    where
        E: rasn::Encode + types::Constructed<RL, EL>,
    {
        self.stack.pop();
        if let Some(v) = value {
            let mut inner = Self::new();
            v.encode(&mut inner)?;
            match inner.to_json()? {
                Value::Object(map) => {
                    let parent = self.constructed_stack.last_mut().ok_or_else(|| err("group outside of a SEQUENCE"))?;
                    for (k, v) in map {
                        parent.insert(k, v);
                    }
                }
                _ => return Err(err("extension addition group is not a SEQUENCE")),
            }
        }
        Ok(())
    }

    fn codec(&self) -> Codec {
        Codec::Jer
    }
}

## 3.0.3

Fixes from #123; results change where they were wrong:

- Add a quantity to a DateTime in the value's own offset and keep that offset, as the spec says; the result no
  longer depends on the server's timezone (fhirpath.js uses server local time here) #124
- `toString()` on a Boolean returns `'true'` / `'false'` instead of `'True'` / `'False'` #125
- `''.startsWith('')` and `''.endsWith('')` return true #126
- `is` and `as` bind tighter than `|` and comparisons, as the spec orders them: `x > y as dateTime` compares
  instead of returning empty, `1 | 1 is Integer` is `[1, true]`, `1 > 2 is Boolean` raises #127

## 3.0.2

- Multiply a Quantity by a number and divide it by a number with `*` and `/`; a Quantity, date or resource operand
  no longer crashes the error message of number and boolean operators #118
- Negate a Quantity with unary `-`, also a number or Quantity read from resource data; unary minus no longer changes
  a list-valued context variable #119

## 3.0.1

- Type `model` and `options` of `evaluate` and `compile` as the exported `Model` and `Options` TypedDicts; `models`
  is typed as `Model` values. Runtime is unchanged; type-checked callers that pass a plain `dict` annotate it as
  `Model` or `Options`

## 3.0.0

**Breaking changes**

- `evaluate` and `compile` return date/time and Quantity values as `str`; `returnRawData` keeps the objects
- Date-only values are `Date`, not `DateTime`
- String functions raise on date/time values
- Member access returns a primitive and its `_x` element as one item: count(), first()/last(), comparisons and
  output see one value; `.id`, `.extension`, `children()` and `descendants()` on it read the element
- `=`, `!=` and `~` compare every item of a collection, not only the first; `~` ignores order
- `where()` and `exists(criteria)` drop items whose criteria is a resource `false`
- `not()` raises on more than one item instead of returning an empty collection

**Changes**

- Keep date/time values typed so comparisons respect timezone offsets #102 @ruscoder
- Add a Date type for date-only values #103 @ruscoder
- Return Quantity values as text from evaluate #105 @ruscoder
- Fix date/time comparison and error cases #107 @ruscoder
- Fix regressions against 2.2.4 in date comparison, comparator Quantities and speed #110 @ruscoder
- Fix DateTime + time quantity at every precision and timezone offset #94 @ruscoder
- Fix Time + time quantity at every precision and without an offset #96 @ruscoder
- Fix subtracting months from a year-only date #99 @ruscoder
- Allow python-dateutil 3 and 4 #92 @itzzdev09
- Add hasValue() and keep a primitive and its extensions as one item #91 @pradeeppeddineni
- Compare every item of multi-item collections in =, != and ~ #87 @oldrobotdev
- Run error test cases and make not() fail on multiple items #90 @pradeeppeddineni
- Fix where() filtering for boolean fields #86 @vera-rubin
- Keep non-boolean values such as `0`, `""` and `{}` in where() criteria #112 @ruscoder
- Treat null placeholders in primitive arrays as items without a value in string, math, logic, aggregate and
  set functions #115 @ruscoder

## 2.2.5

- Fix sum(), min(), max() and avg() for values coming from a resource #84 @DG47
- Raise on converting a FHIR Quantity that has a comparator #85 @cpruijsen

## 2.2.4

- Fix join() to return empty collection for empty input #77 @alexlipovka

## 2.2.3

- Fix evaluate() converting floats to Decimal in the input resource #75 @ruscoder

## 2.2.2

- Fix is_true regression for ResourceNode-wrapped booleans #72 @ruscoder

## 2.2.1

- Add support for coalesce function #70 @ruscoder
- Fix to_date and to_datetime conversion error @ir4y

## 2.2.0

- Add helpers for compile_as_first and compile_as_array #63 @projkov @ruscoder
- Add py.typed marker, specify types for compile, evaluate
- Drop support for python 3.9

## 2.1.0

- Fix bug with $this evaluation context in function invocations #60 @brianpos
- Add traceFn option for trace function callback #57 @brianpos
- Add returnRawData option for getting output in raw format #59 @brianpos
- Add propName/index props to ResourceNode #58 @brianpos

## 2.0.3

- Fix runtime error when there is a decimal in context @ir4y

## 2.0.2

- Increase performance of parsing #54 @ruscoder

## 2.0.1

- Fix of the bug with multiple user-defined functions @kpcurai @ruscoder

## 2.0.0

- Raise an error in case of accessing undefined env variable #50 @ruscoder
- Add support for user defined functions #49 @ruscoder

## 1.2.1

- Upgrade paython-dateutil #46 @kpcurai

## 1.2.0

- Support collection.abc.Mapping as resource instead of only dict #44 @axelv

## 1.0.0

- Implement all fhirpath specification, pass all tests from fhirpath-js @atuonufure

## 0.2.2

- Fix bug with $this calculation @ir4y

## 0.2.1

- Issue 21 by @ir4y in #22 Add extensions support

## 0.1.2

- Setup automatice releases with github actions

## 0.1.1

- Fix datetime functions #19

## 0.1.0

- Initial release

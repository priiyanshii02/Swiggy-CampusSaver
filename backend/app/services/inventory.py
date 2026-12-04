from app.models.inventory_movement import InventoryMovement


def record_inventory_movement(
    db,
    *,
    listing_id: int,
    booking_id: int | None,
    movement_type: str,
    previous_quantity: int,
    new_quantity: int,
    reason: str,
) -> InventoryMovement:
    movement = InventoryMovement(
        listing_id=listing_id,
        booking_id=booking_id,
        movement_type=movement_type,
        quantity_change=new_quantity - previous_quantity,
        previous_quantity=previous_quantity,
        new_quantity=new_quantity,
        reason=reason,
    )
    db.add(movement)
    return movement
